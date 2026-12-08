"""Atomic DuckDB ingestion using shared row conversion and a bulk SQL load."""

from contextlib import contextmanager
import csv
from datetime import datetime, timezone
from importlib.resources import files
from pathlib import Path
import tempfile

from ..database import require_catalog
from ..reception.domain import SourceChanged, Status
from ..reception.duckdb import row_dict
from ..reception.files import sha256_file
from ..validation import SchemaError
from .rows import read_rows
from .sqlite import IngestionError, IngestionConflict, IngestionResult


def read_duckdb_sql(name):
    return files('churn_pipeline').joinpath('sql', 'duckdb', name).read_text(encoding='utf-8')


class DuckDBIngestor:
    def __init__(self, path, schema):
        import duckdb

        self.path, self.schema = Path(path), schema
        with duckdb.connect(str(self.path), read_only=True) as db:
            require_catalog(db)
            physical = db.execute(read_duckdb_sql('raw_schema.sql')).fetchall()
            expected = [('foto_mes', 'INTEGER'), ('numero_de_cliente', 'BIGINT')]
            expected += [(column, 'DOUBLE') for column in schema.numeric_columns]
            if physical != expected:
                raise SchemaError('El contrato no coincide con la tabla DuckDB; migración explícita requerida')

    @contextmanager
    def connect(self):
        import duckdb

        db = duckdb.connect(str(self.path))
        try:
            db.execute('BEGIN TRANSACTION')
            yield db
            db.execute('COMMIT')
        except BaseException:
            db.execute('ROLLBACK')
            raise
        finally:
            db.close()

    def load(self, receipt, report, source=None):
        """source (etapa 25): la copia saneada que validó `report`; se cargan sus filas. El intento
        y la identidad de la carga siguen siendo los del original recibido."""
        rows_path, rows_sha = ((source.path, source.sha256) if source is not None
                               else (receipt.original.path, receipt.original.sha256))
        if (receipt.status != Status.RECEIVED or not report.passed
                or report.month != receipt.month or report.rows < 1
                or report.unique_clients != report.rows
                or report.schema_sha256 != self.schema.sha256
                or report.input_sha256 != rows_sha
                or report.metadata_sha256 != receipt.metadata_sha256):
            raise IngestionError('Recepción y validación no habilitan esta carga')
        if sha256_file(receipt.original.path) != receipt.original.sha256:
            raise SourceChanged('Original cambiado antes de la carga')
        if source is not None and sha256_file(rows_path) != rows_sha:
            raise SourceChanged('Copia saneada cambiada antes de la carga')
        with self.connect() as db:
            attempt = row_dict(db.execute('SELECT * FROM ops.attempts WHERE attempt_id=?', [receipt.attempt_id]))
            if (attempt is None or attempt['status'] not in (Status.RECEIVED, Status.INGESTED)
                    or (attempt['month'], attempt['sha256'], attempt['metadata_sha256'], attempt['original_path'])
                    != (receipt.month, receipt.original.sha256, receipt.metadata_sha256, str(receipt.original.path))):
                raise IngestionError('Intento no habilitado en el registro de recepción')
            identity = (receipt.original.sha256, receipt.metadata_sha256, self.schema.sha256,
                        attempt['code_version'], attempt['config_version'])
            existing = row_dict(db.execute('SELECT * FROM ops.ingestions WHERE month=?', [receipt.month]))
            now = datetime.now(timezone.utc).isoformat()
            if existing:
                recorded = tuple(existing[key] for key in (
                    'input_sha256', 'metadata_sha256', 'schema_sha256', 'code_version', 'config_version'))
                if recorded != identity:
                    raise IngestionConflict('Mes cargado con otro archivo, metadatos o versión; no se reemplaza')
                count = db.execute(read_duckdb_sql('feature_count.sql'), [receipt.month]).fetchone()[0]
                if count != existing['rows'] or count != report.rows:
                    raise IngestionError('Conteo persistido no coincide con la carga')
                if sha256_file(receipt.original.path) != receipt.original.sha256:
                    raise SourceChanged('Original cambiado al reutilizar la carga')
                self.mark_ingested(db, receipt.attempt_id, now)
                return IngestionResult(receipt.month, count, 'ALREADY_INGESTED', existing['attempt_id'])
            db.execute('INSERT INTO ops.ingestions '
                       '(month,attempt_id,input_sha256,metadata_sha256,schema_sha256,code_version,config_version,rows,ingested_at) '
                       'VALUES (?,?,?,?,?,?,?,?,?)',
                       [receipt.month, receipt.attempt_id, *identity, report.rows, now])
            # Reuse exact Python conversion: no second interpretation of raw IDs,
            # missing tokens or month inference by the database CSV parser.
            types = {'foto_mes': 'INTEGER', 'numero_de_cliente': 'BIGINT',
                     **dict.fromkeys(self.schema.numeric_columns, 'DOUBLE')}
            with tempfile.TemporaryDirectory(prefix='.ingestion-', dir=self.path.parent) as directory:
                normalized = Path(directory) / 'normalized.csv'
                count = 0
                with normalized.open('x', encoding='utf-8', newline='') as handle:
                    writer = csv.writer(handle)
                    writer.writerow(types)
                    for row in read_rows(rows_path, receipt.month, self.schema):
                        writer.writerow(row)
                        count += 1
                if count != report.rows:
                    raise IngestionError('Cantidad convertida diferente de la validación')
                db.execute(read_duckdb_sql('ingest_csv.sql'), [str(normalized), types])
            count = db.execute(read_duckdb_sql('feature_count.sql'), [receipt.month]).fetchone()[0]
            if count != report.rows:
                raise IngestionError('Cantidad cargada diferente de la validación')
            if sha256_file(receipt.original.path) != receipt.original.sha256:
                raise SourceChanged('El original cambió durante la carga; rollback')
            self.mark_ingested(db, receipt.attempt_id, now)
            return IngestionResult(receipt.month, count, 'INGESTED', receipt.attempt_id)

    @staticmethod
    def mark_ingested(db, attempt_id, now):
        db.execute('UPDATE ops.attempts SET status=?,updated_at=? WHERE attempt_id=?',
                   [Status.INGESTED.value, now, attempt_id])
