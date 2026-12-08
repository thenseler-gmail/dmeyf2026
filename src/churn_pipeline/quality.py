"""Immutable validation history for the DS dashboard; caller holds operation lock."""

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import uuid

from .database import require_catalog
from .reception.domain import parse_month


RAW_NODE = '02_VALIDACION_RAW'
MATRIX_NODE = '05_VALIDACION_FEATURES'
SCORE_NODE = '06_SCORING'
PERSIST_NODE = '07_PERSISTENCIA_SCORES'
PROVISIONAL_NODE = '06P_PROVISORIO'   # etapa 23: CSV provisorio y cadena de respaldo al puntuar
CLOSING_NODE = '09C_CIERRE'   # etapa 24: el cierre recortó algo para no pasar los 15 minutos


class QualityStore:
    def __init__(self, path, *, code_version):
        self.path = Path(path)
        if not isinstance(code_version, str) or not code_version.strip():
            raise ValueError('Identificar versión de código del reporte')
        self.code_version = code_version

    @contextmanager
    def connect(self):
        import duckdb

        # Do not create an empty replacement database if the catalog disappeared.
        if not self.path.is_file():
            raise ValueError('Inicializar la base DuckDB antes de registrar validaciones')
        db = duckdb.connect(str(self.path))
        try:
            db.execute('BEGIN TRANSACTION')
            require_catalog(db)
            yield db
            db.execute('COMMIT')
        except BaseException:
            db.execute('ROLLBACK')
            raise
        finally:
            db.close()

    def record_raw(self, receipt, report, report_path):
        return self.record(run_id='raw:' + receipt.attempt_id, month=receipt.month, node=RAW_NODE,
                           contract_sha256=report.schema_sha256, report=report.to_dict(),
                           attempt_id=receipt.attempt_id, report_path=report_path)

    def record_matrix(self, report, report_path, *, run_id):
        return self.record(run_id=run_id, month=report['month'], node=MATRIX_NODE,
                           contract_sha256=report['plan_sha256'], report=report,
                           report_path=report_path)

    def record_failure(self, month, contract_sha256, error, *, run_id):
        # Aggregate classification only: exception text can contain customer data.
        from .features import HistoryMissing
        from .validation import SchemaError

        code = ('HISTORY_MISSING' if isinstance(error, HistoryMissing) else
                'FEATURE_SCHEMA_ERROR' if isinstance(error, SchemaError) else 'FEATURE_EXECUTION_ERROR')
        report = {'month': month, 'plan_sha256': contract_sha256, 'status': 'ERROR',
                  'passed': False, 'error_type': type(error).__name__,
                  'issues': [{'code': code, 'severity': 'ERROR', 'count': 1}]}
        return self.record(run_id=run_id, month=month, node=MATRIX_NODE,
                           contract_sha256=contract_sha256, report=report)

    def record(self, *, month, node, contract_sha256, report, run_id=None,
               attempt_id=None, report_path=None):
        parse_month(f'{month}.csv')
        if node not in (RAW_NODE, MATRIX_NODE, SCORE_NODE, PERSIST_NODE, '03A_GUARDIA', '03B_IMPUTACION', '04_REFRESCO', PROVISIONAL_NODE, '08_ESTRATEGIA_ENVIO', '09_DASHBOARDS', CLOSING_NODE) or not contract_sha256:
            raise ValueError('Identificar nodo y contrato de validación')
        run_id = run_id or uuid.uuid4().hex
        detail = report.get('validation', report)
        status = detail['status']
        issues = detail.get('issues', [])
        canonical = json.dumps(report, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)
        sha256 = hashlib.sha256(canonical.encode('utf-8')).hexdigest()
        identity = (month, node, contract_sha256, attempt_id, self.code_version, sha256)
        with self.connect() as db:
            existing = db.execute('SELECT month,node,contract_sha256,attempt_id,code_version,report_sha256 '
                                  'FROM ops.validation_runs WHERE run_id=?', [run_id]).fetchone()
            if existing:
                if existing != identity:
                    raise ValueError('El evento ya existe con otra identidad o contenido; no se reemplaza')
                return run_id
            db.execute('INSERT INTO ops.validation_runs '
                       '(run_id,month,node,attempt_id,contract_sha256,code_version,status,recorded_at,'
                       'report_path,report_sha256,report_json) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                       [run_id, month, node, attempt_id, contract_sha256, self.code_version, status,
                        datetime.now(timezone.utc).isoformat(), str(report_path) if report_path else None,
                        sha256, canonical])
            if issues:
                db.executemany('INSERT INTO ops.validation_issues '
                           '(run_id,issue_no,code,severity,column_name,occurrence_count) VALUES (?,?,?,?,?,?)',
                           [[run_id, index, issue['code'], issue['severity'], issue.get('column'), issue.get('count', 1)]
                            for index, issue in enumerate(issues, 1)])
        return run_id
