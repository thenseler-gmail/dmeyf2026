"""Registro operativo persistente. No almacena datos ni scores de clientes."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3

from .domain import Publication, Receipt, Status


class SQLiteRegistry:
    """Adaptador inicial para una VM; el servicio no depende de SQL específico."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS attempts (
                    attempt_id TEXT PRIMARY KEY,
                    month INTEGER,
                    status TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    first_arrival_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    previous_attempt_id TEXT REFERENCES attempts(attempt_id),
                    code_version TEXT NOT NULL,
                    config_version TEXT NOT NULL,
                    metadata_sha256 TEXT,
                    sha256 TEXT,
                    size_bytes INTEGER CHECK(size_bytes >= 0),
                    original_path TEXT,
                    input_path TEXT,
                    error TEXT
                );
                CREATE INDEX IF NOT EXISTS attempts_month ON attempts(month);
                CREATE TABLE IF NOT EXISTS publications (
                    month INTEGER PRIMARY KEY,
                    attempt_id TEXT NOT NULL UNIQUE REFERENCES attempts(attempt_id),
                    sha256 TEXT NOT NULL,
                    metadata_sha256 TEXT NOT NULL,
                    first_arrival_at TEXT NOT NULL,
                    published_at TEXT NOT NULL,
                    reference TEXT NOT NULL
                );
            """)

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def latest_attempt(self, month):
        with self._connect() as db:
            row = db.execute("SELECT * FROM attempts WHERE month = ? ORDER BY rowid DESC LIMIT 1",
                             (month,)).fetchone()
            return dict(row) if row else None

    def start(self, attempt_id, month, started_at, code_version, config_version, previous_id):
        with self._connect() as db:
            db.execute("""INSERT INTO attempts
                (attempt_id, month, status, started_at, first_arrival_at, updated_at,
                 code_version, config_version, previous_attempt_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                       (attempt_id, month, Status.RECEIVING, started_at, started_at,
                        started_at, code_version, config_version, previous_id))

    def pending_attempt(self, month, exclude_id):
        # Un fallo posterior no debe ocultar una recepción anterior inconclusa.
        with self._connect() as db:
            row = db.execute("""SELECT * FROM attempts WHERE month=? AND attempt_id != ?
                AND status IN (?, ?) ORDER BY rowid DESC LIMIT 1""",
                             (month, exclude_id, Status.RECEIVING, Status.RECEIVED)).fetchone()
            return dict(row) if row else None

    def identify(self, attempt_id, stored, metadata_sha256, now):
        with self._connect() as db:
            db.execute("""UPDATE attempts SET sha256=?, size_bytes=?, original_path=?,
                metadata_sha256=?, updated_at=? WHERE attempt_id=?""",
                       (stored.sha256, stored.size_bytes, str(stored.path), metadata_sha256,
                        now, attempt_id))

    def first_arrival(self, month):
        # Límite conservador: corregir el archivo no reinicia el SLA del mes.
        with self._connect() as db:
            return db.execute("SELECT MIN(first_arrival_at) FROM attempts WHERE month=?",
                              (month,)).fetchone()[0]

    def finish(self, attempt_id, status, now, *, first_arrival_at=None, input_path=None, error=None):
        if status in (Status.PUBLISHED, Status.RECEIVING):
            raise ValueError("Usar start o record_publication para esa transición")
        with self._connect() as db:
            changed = db.execute("""UPDATE attempts SET status=?, updated_at=?,
                first_arrival_at=COALESCE(?, first_arrival_at),
                input_path=COALESCE(?, input_path), error=?
                WHERE attempt_id=? AND status != ?""",
                       (status, now, first_arrival_at, str(input_path) if input_path else None,
                        error, attempt_id, Status.PUBLISHED))
            if changed.rowcount != 1:
                raise ValueError("Intento inexistente o ya publicado")

    def publication(self, month):
        with self._connect() as db:
            row = db.execute("SELECT * FROM publications WHERE month=?", (month,)).fetchone()
            return Publication(**dict(row)) if row else None

    def last_published_month(self):
        with self._connect() as db:
            return db.execute("SELECT MAX(month) FROM publications").fetchone()[0]

    def record_publication(self, receipt: Receipt, *, published_at: str, reference: str):
        """Para el futuro publicador, DESPUÉS de verificar todas las entregas.

        Registrar aquí no genera ni verifica CSV/dashboards. No se llama desde
        recepción. Una interrupción entre archivos y BD exigirá reconciliación.
        """
        if receipt.status != Status.RECEIVED or not reference.strip():
            raise ValueError("Publicación requiere recepción válida y referencia")
        with self._connect() as db:
            row = db.execute("SELECT * FROM attempts WHERE attempt_id=?",
                             (receipt.attempt_id,)).fetchone()
            if (row is None or row["status"] not in (Status.RECEIVED, Status.INGESTED)
                    or (row["month"], row["sha256"], row["metadata_sha256"])
                    != (receipt.month, receipt.original.sha256, receipt.metadata_sha256)):
                raise ValueError("Intento no habilitado para publicación")
            db.execute("""INSERT INTO publications
                (month, attempt_id, sha256, metadata_sha256, first_arrival_at, published_at, reference)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                       (receipt.month, receipt.attempt_id, receipt.original.sha256,
                        receipt.metadata_sha256, row["first_arrival_at"], published_at, reference))
            db.execute("UPDATE attempts SET status=?, updated_at=? WHERE attempt_id=?",
                       (Status.PUBLISHED, published_at, receipt.attempt_id))
