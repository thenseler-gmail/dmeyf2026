"""Lectura de features por lotes, sin copiar toda la historia a memoria."""

from contextlib import contextmanager
import csv
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import uuid

from ..validation import SchemaError
from .validation import MatrixValidator, MatrixValidationError, client_digest
from .plan import previous_month
from .sql import build_query, float32, read_sql


class HistoryMissing(ValueError):
    pass


class FeatureReader:
    def __init__(self, path):
        self.path = Path(path).resolve()

    @contextmanager
    def rows(self, month, plan, *, allow_missing_history=False):
        if getattr(plan, "recipe", None) == "PAQ_MAIN":
            raise SchemaError("PAQ MAIN requiere --engine duckdb")
        db = sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True)
        try:
            db.execute("BEGIN")  # Mismo snapshot para cobertura y consulta de features.
            schema_row = db.execute(read_sql("schema.sql")).fetchone()
            if not schema_row or tuple(json.loads(schema_row[0])) != plan.raw_columns:
                raise SchemaError("El plan no coincide con el esquema de datos cargado")
            required = [previous_month(month, lag) for lag in range(plan.max_lag + 1)]
            records = db.execute(read_sql("history.sql"), {"month": month}).fetchall()
            months = {row[0]: row[1] for row in records}
            if month not in months:
                raise HistoryMissing("El mes actual no está cargado")
            missing = [past for past in required[1:] if past not in months]
            if missing and not allow_missing_history:
                raise HistoryMissing("Cargar primero los meses históricos: " + ", ".join(map(str, missing)))
            count = db.execute(read_sql("count.sql"), {"month": month}).fetchone()[0]
            if count < 1 or count != months[month]:
                raise ValueError("Conteo del mes no coincide con la ingesta")
            expected_clients = client_digest(db.execute(read_sql("client_ids.sql"), {"month": month}))
            db.create_function("churn_f32", 1, float32, deterministic=True)
            sql, parameters = build_query(plan, month)
            cursor = db.execute(sql, parameters)
            yield cursor, {"matrix_columns": [c[0] for c in cursor.description],
                           "expected_client_sha256": expected_clients, "rows": count, "required_months": required,
                           "missing_history_months": missing,
                           "partial_history_allowed": allow_missing_history,
                           "source_ingestions": [dict(zip(("month", "rows", "input_sha256", "schema_sha256"), row))
                                                 for row in records if row[0] in required]}
        finally:
            db.close()

    def calculate(self, month, plan, *, output=None, allow_missing_history=False):
        """Resumen y CSV opcional; sin salida no materializa una matriz en disco."""
        output = Path(output).resolve() if output else None
        if output == self.path:
            raise ValueError("La salida no puede reemplazar la base")
        temporary, writer, handle = None, None, None
        try:
            with self.rows(month, plan, allow_missing_history=allow_missing_history) as (cursor, summary):
                if output:
                    output.parent.mkdir(parents=True, exist_ok=True)
                    temporary = output.with_name("." + output.name + "." + uuid.uuid4().hex + ".tmp")
                    handle = temporary.open("x", encoding="utf-8", newline="")
                    writer = csv.writer(handle)
                    writer.writerow(["numero_de_cliente", *plan.columns])
                validator = MatrixValidator(summary["matrix_columns"], plan.columns,
                                            summary["rows"], summary["expected_client_sha256"],
                                            missing_history=summary["missing_history_months"])
                count, missing_values = 0, 0
                for row in cursor:
                    validator.add(row)
                    count += 1
                    missing_values += sum(value is None for value in row[1:])
                    if writer:
                        writer.writerow(row)
                validation = validator.finish()
                if not validation["passed"]:
                    raise MatrixValidationError({**summary, "month": month,
                                                 "plan_sha256": plan.sha256, "plan_version": plan.version,
                                                 "validation": validation, "output": None,
                                                 "campaign_generated": False})
                if handle:
                    handle.flush()
                    os.fsync(handle.fileno())
                    handle.close()
                    handle = None
                    os.replace(temporary, output)
                result = {**summary, "month": month, "feature_count": len(plan.columns),
                          "missing_values": missing_values, "validation": validation, "plan_sha256": plan.sha256,
                          "plan_version": plan.version, "dtype": "float32", "output": str(output) if output else None,
                          "campaign_generated": False}
                if output:
                    digest = hashlib.sha256()
                    with output.open("rb") as source:
                        for block in iter(lambda: source.read(1024 * 1024), b""):
                            digest.update(block)
                    result["output_sha256"] = digest.hexdigest()
                return result
        finally:
            if handle:
                handle.close()
            if temporary:
                temporary.unlink(missing_ok=True)
