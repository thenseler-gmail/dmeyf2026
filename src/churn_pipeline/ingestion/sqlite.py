"""Adaptador de ingesta para una VM, compartiendo la BD del registro operativo."""

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3

from ..reception.domain import SourceChanged, Status
from ..reception.files import sha256_file
from ..validation import SchemaError
from .rows import read_rows


class IngestionError(ValueError):
    pass


class IngestionConflict(IngestionError):
    pass


@dataclass(frozen=True)
class IngestionResult:
    month: int
    rows: int
    status: str
    original_attempt_id: str


def quoted(name):
    return '"' + name.replace('"', '""') + '"'


class SQLiteIngestor:
    def __init__(self, path, schema, *, batch_size=1000):
        if type(batch_size) is not int or batch_size < 1:
            raise ValueError("batch_size debe ser un entero positivo")
        self.path, self.schema, self.batch_size = Path(path), schema, batch_size
        all_columns = ["foto_mes", "numero_de_cliente", *schema.numeric_columns]
        if len({c.casefold() for c in all_columns}) != len(all_columns):
            raise SchemaError("SQLite no distingue nombres de columna por mayúsculas")
        signature = json.dumps(schema.numeric_columns, ensure_ascii=False)
        with self.connect() as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='attempts'").fetchone():
                raise IngestionError("Inicializar primero el registro de recepción en esta BD")
            db.execute("CREATE TABLE IF NOT EXISTS ingestion_schema (id INTEGER PRIMARY KEY CHECK(id=1), columns_json TEXT NOT NULL)")
            existing = db.execute("SELECT columns_json FROM ingestion_schema WHERE id=1").fetchone()
            if existing and existing[0] != signature:
                raise SchemaError("Cambió el esquema físico; se requiere migración explícita")
            db.execute("INSERT OR IGNORE INTO ingestion_schema VALUES (1, ?)", (signature,))
            db.execute("""CREATE TABLE IF NOT EXISTS ingestions (
                month INTEGER PRIMARY KEY,
                attempt_id TEXT NOT NULL REFERENCES attempts(attempt_id),
                input_sha256 TEXT NOT NULL, metadata_sha256 TEXT NOT NULL,
                schema_sha256 TEXT NOT NULL, code_version TEXT NOT NULL,
                config_version TEXT NOT NULL, rows INTEGER NOT NULL CHECK(rows>0),
                ingested_at TEXT NOT NULL
            )""")
            features = ", ".join(quoted(c) + " REAL" for c in schema.numeric_columns)
            db.execute(f"""CREATE TABLE IF NOT EXISTS clientes_mes (
                foto_mes INTEGER NOT NULL REFERENCES ingestions(month),
                numero_de_cliente INTEGER NOT NULL CHECK(numero_de_cliente>=0),
                {features}, PRIMARY KEY(foto_mes, numero_de_cliente)
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS clientes_historia ON clientes_mes(numero_de_cliente, foto_mes)")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def load(self, receipt, report):
        if (receipt.status != Status.RECEIVED or not report.passed
                or report.month != receipt.month or report.rows < 1
                or report.unique_clients != report.rows
                or report.schema_sha256 != self.schema.sha256
                or report.input_sha256 != receipt.original.sha256
                or report.metadata_sha256 != receipt.metadata_sha256):
            raise IngestionError("Recepción y validación no habilitan esta carga")
        if sha256_file(receipt.original.path) != receipt.original.sha256:
            raise SourceChanged("Original cambiado antes de la carga")
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            attempt = db.execute("SELECT * FROM attempts WHERE attempt_id=?", (receipt.attempt_id,)).fetchone()
            if (attempt is None or attempt["status"] not in (Status.RECEIVED, Status.INGESTED)
                    or (attempt["month"], attempt["sha256"], attempt["metadata_sha256"], attempt["original_path"])
                    != (receipt.month, receipt.original.sha256, receipt.metadata_sha256, str(receipt.original.path))):
                raise IngestionError("Intento no habilitado en la base de recepción")
            identity = (receipt.original.sha256, receipt.metadata_sha256, self.schema.sha256,
                        attempt["code_version"], attempt["config_version"])
            existing = db.execute("SELECT * FROM ingestions WHERE month=?", (receipt.month,)).fetchone()
            now = datetime.now(timezone.utc).isoformat()
            if existing:
                recorded = tuple(existing[key] for key in (
                    "input_sha256", "metadata_sha256", "schema_sha256", "code_version", "config_version"))
                if recorded != identity:
                    raise IngestionConflict("Mes cargado con otro archivo, metadatos o versión; no se reemplaza")
                count = db.execute("SELECT COUNT(*) FROM clientes_mes WHERE foto_mes=?", (receipt.month,)).fetchone()[0]
                if count != existing["rows"] or count != report.rows:
                    raise IngestionError("Conteo persistido no coincide con la carga")
                if sha256_file(receipt.original.path) != receipt.original.sha256:
                    raise SourceChanged("Original cambiado al reutilizar la carga")
                db.execute("UPDATE attempts SET status=?, updated_at=? WHERE attempt_id=?",
                           (Status.INGESTED, now, receipt.attempt_id))
                return IngestionResult(receipt.month, count, "ALREADY_INGESTED", existing["attempt_id"])
            db.execute("""INSERT INTO ingestions
                (month, attempt_id, input_sha256, metadata_sha256, schema_sha256, code_version, config_version, rows, ingested_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""", (receipt.month, receipt.attempt_id, *identity, report.rows, now))
            columns = ["foto_mes", "numero_de_cliente", *self.schema.numeric_columns]
            sql = "INSERT INTO clientes_mes (" + ",".join(map(quoted, columns)) + ") VALUES (" + ",".join("?" for _ in columns) + ")"
            count, batch = 0, []
            for row in read_rows(receipt.original.path, receipt.month, self.schema):
                batch.append(row)
                count += 1
                if len(batch) >= self.batch_size:
                    db.executemany(sql, batch)
                    batch = []
            if batch:
                db.executemany(sql, batch)
            if count != report.rows:
                raise IngestionError("Cantidad cargada diferente de la validación")
            if sha256_file(receipt.original.path) != receipt.original.sha256:
                raise SourceChanged("El original cambió durante la carga; rollback")
            db.execute("UPDATE attempts SET status=?, updated_at=? WHERE attempt_id=?",
                       (Status.INGESTED, now, receipt.attempt_id))
            return IngestionResult(receipt.month, count, "INGESTED", receipt.attempt_id)
