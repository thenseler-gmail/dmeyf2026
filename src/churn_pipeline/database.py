"""Explicit DuckDB catalog installation. Caller must hold the operation lock."""

import hashlib
from importlib.resources import files
from pathlib import Path


MIGRATIONS = (
    '001_schemas.sql', '002_clientes_mes.sql', '003_helpers.sql',
    '004_features_b0_v1.sql', '005_reception.sql', '006_ingestion.sql', '007_quality.sql', '008_features_paq_main.sql', '009_scores.sql', '010_campaigns.sql', '011_materialized_paq.sql', '012_narrow_rank_paq.sql', '013_evaluation.sql', '014_adaptive_send.sql',
)


class CatalogError(ValueError):
    pass


def sql_assets():
    folder = files('churn_pipeline').joinpath('sql', 'duckdb')
    return [(name, folder.joinpath(name).read_bytes()) for name in MIGRATIONS]


def require_catalog(db):
    """Read-only verification; never repairs a missing or changed migration."""
    rows = db.execute('SELECT version,sha256 FROM ops.schema_migrations ORDER BY version').fetchall()
    expected = [(name, hashlib.sha256(content).hexdigest()) for name, content in sql_assets()]
    if rows != expected:
        raise CatalogError('Catálogo DuckDB incompleto o cambiado: ejecutar instalación revisada')


def install_catalog(path, *, code_revision):
    """Create or upgrade a verified prefix; changes and ledger commit together.

    Does not convert SQLite or replace existing monthly data. Existing
    unversioned files are rejected. All connections close on return.
    """
    import duckdb

    if not isinstance(code_revision, str) or not code_revision.strip():
        raise CatalogError('Identificar la revisión de código de la instalación')
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    existed = path.exists()
    db = duckdb.connect(str(path))
    try:
        db.execute('BEGIN TRANSACTION')
        assets = sql_assets()
        if existed:
            present = db.execute("SELECT 1 FROM information_schema.tables "
                                 "WHERE table_schema='ops' AND table_name='schema_migrations'").fetchone()
            if not present:
                raise CatalogError('Base existente sin registro de migraciones: revisar manualmente')
            recorded = db.execute('SELECT version,sha256 FROM ops.schema_migrations ORDER BY version').fetchall()
            expected = [(name, hashlib.sha256(content).hexdigest()) for name, content in assets]
            if not recorded or recorded != expected[:len(recorded)]:
                raise CatalogError('Historial SQL desconocido, discontinuo o con checksum modificado')
        else:
            recorded = []
        applied = []
        for name, content in assets[len(recorded):]:
            db.execute(content.decode('utf-8'))
            db.execute('INSERT INTO ops.schema_migrations (version,sha256,code_revision) VALUES (?,?,?)',
                       [name, hashlib.sha256(content).hexdigest(), code_revision])
            applied.append(name)
        db.execute('COMMIT')
        return applied
    except BaseException:
        db.execute('ROLLBACK')
        raise
    finally:
        db.close()
