"""Interfaz manual de los nodos disponibles del pipeline."""

import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import uuid

try:
    import duckdb
except ImportError:
    duckdb = None

DATABASE_ERRORS = (sqlite3.Error, duckdb.Error) if duckdb else (sqlite3.Error,)

from .quality import QualityStore, SCORE_NODE, PERSIST_NODE
from .score_store import ScoreStore
from .scoring import NativeEnsemble, score_month
from .database import install_catalog
from .reception import FileLock, FileStore, Reception, SQLiteRegistry, DuckDBRegistry
from .reception.domain import (
    Busy, Conflict, InvalidInput, OutOfOrder, ReconciliationRequired,
    SourceChanged, Status, metadata_hash,
)
from .reception.domain import parse_month
from .validation import SchemaError, load_schema, validate_csv
from .validation.report import write_report
from .ingestion import IngestionConflict, SQLiteIngestor, DuckDBIngestor
from .pipeline import ValidationRejected, receive_validate_and_ingest
from .features import FeatureReader, HistoryMissing, load_plan, DuckDBFeatureReader, MatrixValidationError


def code_identity():
    """Identifica los fuentes ejecutados, incluso sin checkout Git instalado."""
    root = Path(__file__).resolve().parent
    digest = hashlib.sha256()
    for path in sorted(p for p in root.rglob("*") if p.suffix in (".py", ".sql")):
        name = path.relative_to(root).as_posix().encode()
        content = path.read_bytes()
        digest.update(len(name).to_bytes(8, "big") + name)
        digest.update(len(content).to_bytes(8, "big") + content)
    return "source-sha256:" + digest.hexdigest()


def database_path(root, engine):
    if engine == "duckdb" and duckdb is None:
        raise ValueError('Instalar DuckDB con: python -m pip install ".[duckdb]"')
    state = Path(root).resolve() / "state"
    other = state / ("registry.sqlite3" if engine == "duckdb" else "churn.duckdb")
    if other.exists():
        raise ValueError("El root ya contiene otra base: usar un root separado para cada motor")
    return state / ("churn.duckdb" if engine == "duckdb" else "registry.sqlite3")


def build_reception(root, *, schema=None, engine="sqlite"):
    root = Path(root).resolve()
    effective = {
        "command": "cargar" if schema else "recibir", "root": str(root), "registry": engine + "-v1",
        "input_policy": "outside-input", "calendar_policy": "later-than-published",
    }
    if schema is not None:
        effective["schema_sha256"] = schema.sha256
    config_version = metadata_hash(effective)
    return Reception(
        FileStore(root), (DuckDBRegistry if engine == "duckdb" else SQLiteRegistry)(database_path(root, engine)),
        FileLock(root / "state" / "operation.lock"),
        code_version=code_identity(), config_version=config_version,
    )


def build_ingestor(root, schema, *, engine="sqlite"):
    return (DuckDBIngestor if engine == "duckdb" else SQLiteIngestor)(database_path(root, engine), schema)


def parser():
    result = argparse.ArgumentParser(
        prog="churn-pipeline",
        description="Pipeline mensual de churn: datos, modelos, marketing y dashboards.",
    )
    commands = result.add_subparsers(dest="command", required=True)
    receive = commands.add_parser("recibir", help="Recibir y registrar un archivo mensual")
    receive.add_argument("archivo", type=Path, help="Archivo completo fuera de input/, por ejemplo inbox/202001.csv")
    receive.add_argument("--root", type=Path, default=Path.cwd(), help="Directorio persistente de operación (por defecto: directorio actual)")
    receive.add_argument("--metadata", type=Path, help="Archivo JSON opcional con metadatos de fuente")
    validate = commands.add_parser("validar", help="Validar datos sin modificarlos ni avanzar el estado mensual")
    validate.add_argument("archivo", type=Path, help="CSV mensual o copia original archivada")
    validate.add_argument("--schema", type=Path, default=Path("config/validation.json"), help="Contrato JSON de columnas y advertencias")
    validate.add_argument("--month", type=int, help="Mes esperado; por defecto se obtiene del nombre yyyymm.csv")
    validate.add_argument("--metadata", type=Path, help="Metadatos de fuente JSON opcionales")
    validate.add_argument("--reference", type=Path, help="Reporte JSON previo válido, del mismo contrato")
    validate.add_argument("--report", type=Path, help="Guardar reporte JSON agregado (se reemplaza si existe)")
    load = commands.add_parser("cargar", help="Recibir, validar e ingresar el mes a la BD; no genera campaña")
    load.add_argument("archivo", type=Path, help="CSV completo en inbox u otra ruta fuera de input")
    load.add_argument("--root", type=Path, default=Path.cwd(), help="Directorio persistente de operación")
    load.add_argument("--schema", type=Path, default=Path("config/validation.json"))
    load.add_argument("--metadata", type=Path)
    load.add_argument("--reference", type=Path, help="Reporte previo válido para comparación")
    features = commands.add_parser("features", help="Calcular B0 desde la BD; todavía no puntúa modelos")
    features.add_argument("month", type=int)
    features.add_argument("--root", type=Path, default=Path.cwd())
    features.add_argument("--plan", type=Path, default=Path("config/features_b0.json"))
    features.add_argument("--allow-missing-history", action="store_true", help="Ensayo explícito con historia parcial; no certifica aptitud del modelo")
    features.add_argument("--export-csv", action="store_true", help="Exportar matriz a artifacts/features (opcional)")
    score = commands.add_parser("puntuar", help="Scores de un release explícito; no decide envíos ni publica campaña")
    score.add_argument("month", type=int)
    score.add_argument("--root", type=Path, default=Path.cwd())
    score.add_argument("--release", type=Path, required=True)
    score.add_argument("--plan", type=Path, required=True)
    score.add_argument("--batch-size", type=int, default=4096)
    score.add_argument("--threads", type=int, default=8)
    score.set_defaults(engine="duckdb")
    persist = commands.add_parser("persistir-scores", help="Reintentar persistencia sin recalcular modelos")
    persist.add_argument("--report", type=Path, required=True)
    persist.add_argument("--root", type=Path, default=Path.cwd())
    persist.set_defaults(engine="duckdb")
    full = commands.add_parser("procesar", help="Ensayo completo: CSV, dos modelos, envíos y dashboards")
    full.add_argument("archivo",type=Path)
    full.add_argument("--root",type=Path,default=Path.cwd())
    full.add_argument("--config",type=Path,default=Path("config/e2e_trial.json"))
    watch = commands.add_parser("vigilar", help="Esperar CSV completo en input/ y ejecutar el DAG")
    watch.add_argument("--root",type=Path,default=Path.cwd())
    watch.add_argument("--config",type=Path,default=Path("config/e2e_trial.json"))
    watch.add_argument("--once",action="store_true",help="Salir tras procesar un mes")
    watch.add_argument("--wait-seconds",type=int,default=300)
    feedback = commands.add_parser("evaluar", help="Ganancia y AUC con etiquetas observadas y rezago t+2")
    feedback.add_argument("--root",type=Path,default=Path.cwd())
    feedback.add_argument("--labels",type=Path,required=True)
    feedback.add_argument("--source",type=Path,required=True)
    feedback.add_argument("--economics",type=Path,default=Path("config/evaluation_main.json"))
    feedback.add_argument("--receipt",type=Path,help="Recibo local si la BD fue copiada desde otra VM")
    feedback.add_argument("--official-strategy",default="tp_main_optuna27")
    columns = commands.add_parser("guardar-columnas", help="Carga inicial del refresco: guardar las columnas de meses de historia ya cargados")
    columns.add_argument("meses", type=int, nargs="+")
    columns.add_argument("--root", type=Path, default=Path.cwd())
    columns.add_argument("--config", type=Path, default=Path("config/e2e_trial.json"))
    columns.add_argument("--threads", type=int, default=8)
    guard = commands.add_parser("guardia", help="Guardia de datos sobre un mes ya cargado: detecta columnas rotas y repara las que llegan en cero")
    guard.add_argument("mes", type=int)
    guard.add_argument("--root", type=Path, default=Path.cwd())
    guard.add_argument("--config", type=Path, default=Path("config/e2e_trial.json"))
    guard.add_argument("--ranges", type=Path, help="Otro archivo de rangos (sin sha256 fijado): solo para el banco de 2019")
    initialize = commands.add_parser("inicializar-bd", help="Instalar o actualizar el catálogo DuckDB explícitamente")
    initialize.add_argument("--root", type=Path, default=Path.cwd())
    for command in (receive, load, features):
        command.add_argument("--engine", choices=("sqlite", "duckdb"), default="sqlite",
                             help="Motor de esta ejecución; DuckDB requiere inicializar-bd. SQLite conserva compatibilidad.")
    return result


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command=="evaluar":
            from .evaluation import evaluate,register_delivery
            from .dashboards import render
            root=args.root.resolve()
            source=json.loads(args.source.read_text(encoding="utf-8"))
            economics=json.loads(args.economics.read_text(encoding="utf-8"))
            with FileLock(root/"state/operation.lock").hold():
                dbpath=database_path(root,"duckdb")
                with duckdb.connect(str(dbpath),read_only=True) as db:
                    references=db.execute('SELECT reference FROM ops.publications p WHERE NOT EXISTS (SELECT 1 FROM core.delivery_campaigns d WHERE d.month=p.month)').fetchall()
                if args.receipt: references=[(str(args.receipt),)]
                for (reference,) in references:
                    receipt=json.loads(Path(reference).read_text(encoding="utf-8"))
                    register_delivery(dbpath,receipt['campaigns'],receipt['official_strategy'])
                result=evaluate(dbpath,args.labels,source,economics)
                result['dashboards']=render(dbpath,root/'dashboards',month=source['month'],official_strategy=args.official_strategy)
                write_report(root/'reports/evaluation'/f"{source['month']}_{result['feedback_id']}.json",result)
            print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
            return 0
        if args.command in ("procesar","vigilar"):
            from .workflow import process_month,watch_once
            if args.command=="procesar":
                summary=process_month(args.archivo,args.root,args.config)
                print(json.dumps(summary,ensure_ascii=False,indent=2,allow_nan=False))
                return 0
            while True:
                try:
                    summary=watch_once(args.root,args.config,wait_seconds=args.wait_seconds)
                except TimeoutError:
                    if args.once: raise
                    continue
                print(json.dumps(summary,ensure_ascii=False,indent=2,allow_nan=False),flush=True)
                if args.once: return 0
        if args.command == "guardar-columnas":
            from .refresh import save_history_matrix
            from .workflow import load_workflow
            cfg = load_workflow(args.config)
            if not cfg.get("refresh"):
                raise ValueError("La configuración no tiene refresco")
            plan = next(s for s in cfg["strategies"] if s["id"] == cfg["refresh"]["strategy"])["plan"]
            root = args.root.resolve()
            with FileLock(root / "state/operation.lock").hold():
                saved = [save_history_matrix(database_path(root, "duckdb"), root, m, plan, threads=args.threads)
                         for m in args.meses]
            print(json.dumps(dict(status="SAVED", months=saved), ensure_ascii=False, indent=2))
            return 0
        if args.command == "guardia":
            from .guard import GUARD_NODE, contract_sha256, plan_masks, run_guard
            from .workflow import load_workflow
            cfg = load_workflow(args.config)
            if not cfg.get("guard") and not args.ranges:
                raise ValueError("La configuración no tiene guardia")
            ranges, expected = (args.ranges.resolve(), None) if args.ranges else (cfg["guard"]["ranges"], cfg["guard"]["ranges_sha256"])
            plan = next(s for s in cfg["strategies"] if s["id"] == cfg["official_strategy"])["plan"]
            root = args.root.resolve()
            with FileLock(root / "state/operation.lock").hold():
                db = database_path(root, "duckdb")
                g = cfg.get("guard") or {}
                # Las familias (etapa 21) vienen de la configuración, también con --ranges (historia del banco).
                report = run_guard(db, args.mes, ranges, plan_masks(plan), expected_sha=expected,
                                   families_path=g.get("families"), families_sha=g.get("families_sha256"),
                                   max_reference_age=g.get("max_reference_age"))  # etapa 26
                if not report["already_guarded"]:
                    QualityStore(db, code_version=code_identity()).record(
                        month=args.mes, node=GUARD_NODE, contract_sha256=contract_sha256(dict(ranges_sha256=report["ranges_sha256"], families_sha256=report.get("families_sha256"), max_reference_age=report.get("max_reference_age"))), report=report,
                        run_id="guard-cli:" + str(args.mes) + ":" + report["ranges_sha256"][:12])
            print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
            return 0
        if args.command == "inicializar-bd":
            root = args.root.resolve()
            with FileLock(root / "state" / "operation.lock").hold():
                path = database_path(root, "duckdb")
                applied = install_catalog(path, code_revision=code_identity())
            print(json.dumps({"status": "READY", "database": str(path), "engine": "duckdb",
                              "applied": applied, "campaign_generated": False}))
            return 0
        engine_options = {"engine": args.engine} if getattr(args, "engine", "sqlite") != "sqlite" else {}
        if args.command == "persistir-scores":
            summary = read_reference(args.report)
            root = args.root.resolve()
            with FileLock(root / "state" / "operation.lock").hold():
                quality = QualityStore(database_path(root, "duckdb"), code_version=code_identity())
                result = persist_scoring_result(root, summary, quality)
            print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
            return 0
        if args.command == "puntuar":
            parse_month(f'{args.month}.csv')
            plan = load_plan(args.plan)
            root = args.root.resolve()
            with FileLock(root / "state" / "operation.lock").hold():
                quality = QualityStore(database_path(root, "duckdb"), code_version=code_identity())
                event_id = uuid.uuid4().hex
                # Failures before manifest validation still get a stable attempt contract.
                contract = metadata_hash({"plan": plan.sha256, "release_path": str(args.release.resolve())})
                report_path = root / "reports" / "scoring" / f"{args.month}_{event_id}.json"
                try:
                    predictor = NativeEnsemble(args.release, args.plan, threads=args.threads)
                    contract = metadata_hash({"plan": plan.sha256, "manifest": predictor.manifest_sha256})
                    output = root / "artifacts" / "scores" / predictor.manifest['release_id'] / str(args.month) / f"{event_id}.csv"
                    summary = score_month(DuckDBFeatureReader(database_path(root, "duckdb")),
                        args.month, plan, predictor, output, batch_size=args.batch_size)
                except (OSError, ValueError, *DATABASE_ERRORS) as error:
                    issues = error.report['validation']['issues'] if isinstance(error, MatrixValidationError) else [
                        {"code": "SCORING_EXECUTION_ERROR", "severity": "ERROR", "count": 1}]
                    failure = dict(month=args.month, status="ERROR", passed=False,
                        issues=issues, error_type=type(error).__name__, campaign_generated=False,
                        plan_sha256=plan.sha256, validation_run_id=event_id, output=None)
                    write_report(report_path, failure)
                    quality.record(month=args.month, node=SCORE_NODE, contract_sha256=contract,
                                   report=failure, report_path=report_path, run_id=event_id)
                    raise
                summary.update(code_version=code_identity(), engine="duckdb", validation_run_id=event_id)
                write_report(report_path, summary)
                quality.record(month=args.month, node=SCORE_NODE, contract_sha256=contract,
                               report=summary, report_path=report_path, run_id=event_id)
                summary['persistence'] = persist_scoring_result(root, summary, quality)
            summary['report_path'] = str(report_path)
            print(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False))
            return 0
        if args.command == "features":
            plan = load_plan(args.plan)
            root = args.root.resolve()
            output = root / "artifacts" / "features" / plan.sha256 / f"{args.month}.csv" if args.export_csv else None
            with FileLock(root / "state" / "operation.lock").hold():
                quality = QualityStore(database_path(root, args.engine), code_version=code_identity()) if args.engine == "duckdb" else None
                event_id = uuid.uuid4().hex
                report_path = root / "reports" / "features" / f"{args.month}_{plan.sha256}.json"
                try:
                    summary = (DuckDBFeatureReader if args.engine == "duckdb" else FeatureReader)(database_path(root, args.engine)).calculate(
                        args.month, plan, output=output, allow_missing_history=args.allow_missing_history)
                except MatrixValidationError as error:
                    error.report.update(code_version=code_identity(), engine=args.engine)
                    if quality is not None:
                        error.report['validation_run_id'] = event_id
                    write_report(report_path, error.report)
                    if quality is not None:
                        quality.record_matrix(error.report, report_path, run_id=event_id)
                    error.args = (str(error) + f"; report={report_path}",)
                    raise
                except (HistoryMissing, SchemaError, OSError, *DATABASE_ERRORS, ValueError) as error:
                    if quality is not None:
                        quality.record_failure(args.month, plan.sha256, error, run_id=event_id)
                    raise
                summary["code_version"] = code_identity()
                summary["engine"] = args.engine
                if quality is not None:
                    summary['validation_run_id'] = event_id
                write_report(report_path, summary)
                if quality is not None:
                    quality.record_matrix(summary, report_path, run_id=event_id)
            summary["report_path"] = str(report_path)
            print(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False))
            return 0
        metadata = None
        if args.metadata:
            try:
                metadata = json.loads(args.metadata.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, UnicodeError) as error:
                raise InvalidInput("El archivo de metadatos no es JSON UTF-8 válido") from error
            if not isinstance(metadata, dict):
                raise InvalidInput("Los metadatos deben ser un objeto JSON")
            metadata_hash(metadata)
        if args.command == "cargar":
            schema = load_schema(args.schema)
            previous = read_reference(args.reference)
            reception = build_reception(args.root, schema=schema, **engine_options)
            ingestor = build_ingestor(args.root, schema, **engine_options)
            quality_options = {"quality_store": QualityStore(database_path(args.root, args.engine), code_version=code_identity())} if args.engine == "duckdb" else {}
            result = receive_validate_and_ingest(reception, ingestor, args.archivo, schema,
                                                metadata=metadata, previous=previous, **quality_options)
            payload = asdict(result)
            payload.update(stage="ingestion", campaign_generated=False,
                           message="Carga parcial: faltan features, modelos y publicación del mes.")
            print(json.dumps(payload, ensure_ascii=False, indent=2, default=str, allow_nan=False))
            return 0
        if args.command == "validar":
            protected = [args.archivo, args.schema, args.metadata, args.reference]
            if args.report and args.report.resolve() in [p.resolve() for p in protected if p]:
                raise InvalidInput("El reporte no puede reemplazar entrada, contrato o referencias")
            schema = load_schema(args.schema)
            month = args.month if args.month is not None else parse_month(args.archivo.name)
            previous = None
            if args.reference:
                try:
                    previous = json.loads(args.reference.read_text(encoding="utf-8"))
                except (json.JSONDecodeError, UnicodeError) as error:
                    raise InvalidInput("La referencia debe ser un reporte JSON UTF-8") from error
                if not isinstance(previous, dict):
                    raise InvalidInput("La referencia debe ser un objeto JSON")
            report = validate_csv(args.archivo, month, schema, metadata=metadata, previous=previous)
            if args.report:
                write_report(args.report, report)
            payload = report.to_dict()
            payload.update(stage="validation", campaign_generated=False, monthly_state_changed=False)
            print(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False))
            return 0 if report.passed else 6
        reception = build_reception(args.root, **engine_options)
        with reception.session(args.archivo, metadata) as receipt:
            payload = asdict(receipt)
            payload["stage"] = "reception"
            payload["campaign_generated"] = False
            payload["message"] = (
                "Mes ya publicado; se devuelve la referencia original."
                if receipt.status == Status.ALREADY_PUBLISHED else
                "Archivo recibido. Validación, scores y campaña aún no ejecutados. "
                "El intento queda RECEIVED; no repetir sin reconciliar."
            )
            print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
        return 0
    except (InvalidInput, OutOfOrder, SchemaError) as error:
        code, status, message = 2, "REJECTED", str(error)
    except Busy as error:
        code, status, message = 3, "BUSY", str(error)
    except (Conflict, IngestionConflict) as error:
        code, status, message = 4, "CONFLICT", str(error)
    except ReconciliationRequired as error:
        code, status, message = 5, "RECONCILIATION_REQUIRED", str(error)
    except ValidationRejected as error:
        code, status, message = 6, "INVALID", str(error)
    except MatrixValidationError as error:
        code, status, message = 8, "INVALID_FEATURES", str(error)
    except HistoryMissing as error:
        code, status, message = 7, "HISTORY_MISSING", str(error)
    except (OSError, *DATABASE_ERRORS, ValueError, SourceChanged, TimeoutError) as error:
        code, status, message = 1, "FAILED", str(error)
    except KeyboardInterrupt:
        print(json.dumps({"status": "INTERRUPTED", "error": "Revisar el intento antes de reintentar."}), file=sys.stderr)
        return 130
    print(json.dumps({"status": status, "error": message}, ensure_ascii=False), file=sys.stderr)
    return code


def read_reference(path):
    if path is None:
        return None
    try:
        result = json.loads(Path(path).read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeError) as error:
        raise InvalidInput("La referencia debe ser JSON UTF-8 válido") from error
    if not isinstance(result, dict):
        raise InvalidInput("La referencia debe ser un objeto JSON")
    return result


def persist_scoring_result(root, summary, quality):
    """Separate immutable persistence report, recoverable without inference."""
    month = summary.get('month')
    if type(month) is not int:
        raise ValueError('El reporte debe identificar un mes válido')
    parse_month(f'{month}.csv')
    event_id = uuid.uuid4().hex
    contract = metadata_hash({k: summary.get(k) for k in
        ('plan_sha256', 'manifest_sha256', 'release_id', 'strategy')})
    report_path = root / 'reports' / 'persistence' / f'{month}_{event_id}.json'
    try:
        result = ScoreStore(database_path(root, 'duckdb')).persist(summary)
    except (OSError, ValueError, *DATABASE_ERRORS) as error:
        failure = dict(month=month, status='ERROR', passed=False, error_type=type(error).__name__,
            issues=[dict(code='SCORE_PERSISTENCE_ERROR', severity='ERROR', count=1)],
            validation_run_id=event_id, campaign_generated=False)
        write_report(report_path, failure)
        quality.record(month=month, node=PERSIST_NODE, contract_sha256=contract,
                       report=failure, report_path=report_path, run_id=event_id)
        raise
    report = dict(result, status='VALID', storage_status=result['status'], passed=True,
                  issues=[], validation_run_id=event_id)
    write_report(report_path, report)
    quality.record(month=month, node=PERSIST_NODE, contract_sha256=contract,
                   report=report, report_path=report_path, run_id=event_id)
    return dict(result, report_path=str(report_path), validation_run_id=event_id)
