"""Run the same registry contract on DuckDB plus migration-specific checks."""

from contextlib import contextmanager
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import duckdb

from churn_pipeline.database import CatalogError, MIGRATIONS, install_catalog, sql_assets
from churn_pipeline.reception.duckdb import DuckDBRegistry
from churn_pipeline.reception.domain import Status, StoredFile


spec = importlib.util.spec_from_file_location(
    'registry_contract', Path(__file__).resolve().parents[1] / 'tests/test_reception_registry.py')
contract = importlib.util.module_from_spec(spec)
spec.loader.exec_module(contract)


class DuckDBRegistryTests(contract.RegistryTests):
    registry_type = DuckDBRegistry
    integrity_error = duckdb.ConstraintException

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'churn.duckdb'
        install_catalog(self.path, code_revision='test')
        self.registry = self.registry_type(self.path)
        self.original = StoredFile(Path('raw/original.csv'), 'hash', 10)

    def test_latest_uses_insertion_order_even_with_equal_or_reversed_clocks(self):
        self.received('a', started='later')
        self.registry.finish('a', Status.FAILED, 'later')
        self.registry.start('b', 202001, 'earlier', 'code', 'config', 'a')
        self.assertEqual(self.registry.latest_attempt(202001)['attempt_id'], 'b')

    def test_previous_attempt_must_exist_and_match_month(self):
        self.received()
        for previous, month in [('missing', 202001), ('a', 202002)]:
            with self.subTest(previous=previous, month=month), self.assertRaises(ValueError):
                self.registry.start('b', month, 'now', 'code', 'config', previous)
        self.assertIsNone(self.registry.latest_attempt(202002))

    def test_published_identity_cannot_be_modified(self):
        receipt = self.received()
        self.registry.record_publication(receipt, published_at='later', reference='campaign')
        with self.assertRaises(ValueError):
            self.registry.identify('a', StoredFile(Path('other'), 'changed', 20), 'other', 'later')
        self.assertEqual(self.registry.latest_attempt(202001)['sha256'], 'hash')

    def test_failure_between_publication_and_status_update_rolls_back_both(self):
        receipt = self.received()
        connect = self.registry._connect

        class FaultConnection:
            def __init__(self, db):
                self.db = db

            def execute(self, sql, parameters=None):
                if sql.startswith('UPDATE ops.attempts SET status='):
                    raise RuntimeError('injected storage failure')
                return self.db.execute(sql, parameters or [])

        @contextmanager
        def failing_connection():
            with connect() as db:
                yield FaultConnection(db)

        with patch.object(self.registry, '_connect', failing_connection), self.assertRaises(RuntimeError):
            self.registry.record_publication(receipt, published_at='later', reference='campaign')
        self.assertIsNone(self.registry.publication(202001))
        self.assertEqual(self.registry.latest_attempt(202001)['status'], Status.RECEIVED)


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'churn.duckdb'

    def install(self):
        return install_catalog(self.path, code_revision='v1')

    def test_installation_is_idempotent_and_preserves_revision(self):
        self.assertEqual(self.install(), list(MIGRATIONS))
        self.assertEqual(install_catalog(self.path, code_revision='v2'), [])
        with duckdb.connect(str(self.path), read_only=True) as db:
            self.assertEqual(db.execute('SELECT DISTINCT code_revision FROM ops.schema_migrations').fetchall(), [('v1',)])

    def test_upgrade_from_initial_four_sql_preserves_raw_rows(self):
        assets = sql_assets()
        with patch('churn_pipeline.database.sql_assets', return_value=assets[:4]):
            self.install()
        with duckdb.connect(str(self.path)) as db:
            db.execute('INSERT INTO core.clientes_mes (foto_mes,numero_de_cliente,mcomisiones) VALUES (202001,1,42)')
        self.assertEqual(self.install(), ['005_reception.sql'])
        with duckdb.connect(str(self.path), read_only=True) as db:
            self.assertEqual(db.execute('SELECT mcomisiones FROM core.clientes_mes').fetchone(), (42.,))

    def test_modified_migration_is_rejected(self):
        self.install()
        with duckdb.connect(str(self.path)) as db:
            db.execute("UPDATE ops.schema_migrations SET sha256='modified' WHERE version='002_clientes_mes.sql'")
        with self.assertRaises(CatalogError):
            self.install()
        with self.assertRaises(CatalogError):
            DuckDBRegistry(self.path)

    def test_unknown_migration_is_rejected(self):
        self.install()
        with duckdb.connect(str(self.path)) as db:
            db.execute("INSERT INTO ops.schema_migrations(version,sha256,code_revision) VALUES ('999_unknown.sql','x','other')")
        with self.assertRaises(CatalogError):
            self.install()

    def test_gap_in_migration_history_is_rejected(self):
        self.install()
        with duckdb.connect(str(self.path)) as db:
            db.execute("DELETE FROM ops.schema_migrations WHERE version='002_clientes_mes.sql'")
        with self.assertRaises(CatalogError):
            self.install()

    def test_failed_upgrade_rolls_back_ddl_and_ledger(self):
        assets = sql_assets()
        with patch('churn_pipeline.database.sql_assets', return_value=assets[:4]):
            self.install()
        broken = [*assets[:4], (assets[4][0], assets[4][1] + b'\nSELECT no_such_function();')]
        with patch('churn_pipeline.database.sql_assets', return_value=broken), self.assertRaises(duckdb.Error):
            self.install()
        with duckdb.connect(str(self.path), read_only=True) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM ops.schema_migrations').fetchone()[0], 4)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='ops' AND table_name='attempts'").fetchone()[0], 0)
        self.assertEqual(self.install(), ['005_reception.sql'])

    def test_unversioned_existing_file_is_not_adopted(self):
        with duckdb.connect(str(self.path)) as db:
            db.execute('CREATE TABLE important_data AS SELECT 42 AS value')
        with self.assertRaises(CatalogError):
            self.install()
        with duckdb.connect(str(self.path), read_only=True) as db:
            self.assertEqual(db.execute('SELECT * FROM important_data').fetchone()[0], 42)

    def test_missing_file_is_not_created_by_registry(self):
        with self.assertRaises(duckdb.Error):
            DuckDBRegistry(self.path)
        self.assertFalse(self.path.exists())
