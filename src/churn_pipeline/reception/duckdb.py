"""DuckDB reception adapter. Caller serializes writes with FileLock.hold()."""

from contextlib import contextmanager
from pathlib import Path

from ..database import require_catalog
from .domain import Publication, Receipt, Status


def row_dict(result):
    names = [column[0] for column in result.description]
    row = result.fetchone()
    return dict(zip(names, row)) if row is not None else None


class DuckDBRegistry:
    def __init__(self, path):
        import duckdb

        self.path = Path(path)
        # Fail on missing files. Opening this adapter never installs a catalog.
        with duckdb.connect(str(self.path), read_only=True) as db:
            require_catalog(db)

    @contextmanager
    def _connect(self):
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

    def latest_attempt(self, month):
        with self._connect() as db:
            return row_dict(db.execute('SELECT * FROM ops.attempts WHERE month=? '
                                       'ORDER BY attempt_order DESC LIMIT 1', [month]))

    def start(self, attempt_id, month, started_at, code_version, config_version, previous_id):
        with self._connect() as db:
            if previous_id is not None:
                previous = db.execute('SELECT month FROM ops.attempts WHERE attempt_id=?', [previous_id]).fetchone()
                if previous is None or previous[0] != month:
                    raise ValueError('El intento anterior debe existir y pertenecer al mismo mes')
            db.execute('INSERT INTO ops.attempts '
                       '(attempt_id,month,status,started_at,first_arrival_at,updated_at,'
                       'code_version,config_version,previous_attempt_id) VALUES (?,?,?,?,?,?,?,?,?)',
                       [attempt_id, month, Status.RECEIVING.value, started_at, started_at, started_at,
                        code_version, config_version, previous_id])

    def pending_attempt(self, month, exclude_id):
        with self._connect() as db:
            return row_dict(db.execute('SELECT * FROM ops.attempts WHERE month=? AND attempt_id!=? '
                                       'AND status IN (?,?) ORDER BY attempt_order DESC LIMIT 1',
                                       [month, exclude_id, Status.RECEIVING.value, Status.RECEIVED.value]))

    def identify(self, attempt_id, stored, metadata_sha256, now):
        with self._connect() as db:
            changed = db.execute('UPDATE ops.attempts SET sha256=?,size_bytes=?,original_path=?,'
                                 'metadata_sha256=?,updated_at=? WHERE attempt_id=? AND status=? '
                                 'RETURNING attempt_id',
                                 [stored.sha256, stored.size_bytes, str(stored.path), metadata_sha256,
                                  now, attempt_id, Status.RECEIVING.value]).fetchone()
            if changed is None:
                raise ValueError('Solo se identifica un intento RECEIVING existente')

    def first_arrival(self, month):
        with self._connect() as db:
            return db.execute('SELECT MIN(first_arrival_at) FROM ops.attempts WHERE month=?', [month]).fetchone()[0]

    def finish(self, attempt_id, status, now, *, first_arrival_at=None, input_path=None, error=None):
        status = Status(status)
        if status in (Status.PUBLISHED, Status.RECEIVING):
            raise ValueError('Usar start o record_publication para esa transición')
        with self._connect() as db:
            changed = db.execute('UPDATE ops.attempts SET status=?,updated_at=?,'
                                 'first_arrival_at=COALESCE(?,first_arrival_at),'
                                 'input_path=COALESCE(?,input_path),error=? '
                                 'WHERE attempt_id=? AND status!=? RETURNING attempt_id',
                                 [status.value, now, first_arrival_at, str(input_path) if input_path else None,
                                  error, attempt_id, Status.PUBLISHED.value]).fetchone()
            if changed is None:
                raise ValueError('Intento inexistente o ya publicado')

    def publication(self, month):
        with self._connect() as db:
            row = row_dict(db.execute('SELECT * FROM ops.publications WHERE month=?', [month]))
            return Publication(**row) if row else None

    def last_published_month(self):
        with self._connect() as db:
            return db.execute('SELECT MAX(month) FROM ops.publications').fetchone()[0]

    def record_publication(self, receipt: Receipt, *, published_at: str, reference: str):
        # Called only by the future publisher after verifying output artifacts.
        if receipt.status != Status.RECEIVED or not reference.strip():
            raise ValueError('Publicación requiere recepción válida y referencia')
        with self._connect() as db:
            row = row_dict(db.execute('SELECT * FROM ops.attempts WHERE attempt_id=?', [receipt.attempt_id]))
            if (row is None or row['status'] not in (Status.RECEIVED, Status.INGESTED)
                    or (row['month'], row['sha256'], row['metadata_sha256'])
                    != (receipt.month, receipt.original.sha256, receipt.metadata_sha256)):
                raise ValueError('Intento no habilitado para publicación')
            db.execute('INSERT INTO ops.publications '
                       '(month,attempt_id,sha256,metadata_sha256,first_arrival_at,published_at,reference) '
                       'VALUES (?,?,?,?,?,?,?)',
                       [receipt.month, receipt.attempt_id, receipt.original.sha256, receipt.metadata_sha256,
                        row['first_arrival_at'], published_at, reference])
            db.execute('UPDATE ops.attempts SET status=?,updated_at=? WHERE attempt_id=?',
                       [Status.PUBLISHED.value, published_at, receipt.attempt_id])
