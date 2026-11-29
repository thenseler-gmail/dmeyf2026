from dataclasses import replace
import csv
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import duckdb

from churn_pipeline.database import install_catalog
from churn_pipeline.ingestion import DuckDBIngestor, IngestionError, IngestionConflict
from churn_pipeline.reception import DuckDBRegistry
from churn_pipeline.reception.domain import Receipt, SourceChanged, Status, StoredFile, metadata_hash
from churn_pipeline.reception.files import sha256_file
from churn_pipeline.validation import load_schema, SchemaError
from churn_pipeline.validation.report import ValidationReport


class DuckDBIngestionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / 'churn.duckdb'
        install_catalog(self.path, code_revision='test')
        self.schema = load_schema(Path(__file__).resolve().parents[1] / 'config/validation.json')
        self.registry = DuckDBRegistry(self.path)
        self.ingestor = DuckDBIngestor(self.path, self.schema)

    def prepared(self, attempt='a', *, duplicate=False, value=0):
        path = self.root / (attempt + '.csv')
        with path.open('w', newline='', encoding='utf-8') as output:
            writer = csv.DictWriter(output, fieldnames=['numero_de_cliente', *self.schema.numeric_columns])
            writer.writeheader()
            for client in (1, 1 if duplicate else 9000000000000):
                row = dict.fromkeys(self.schema.numeric_columns, 1)
                row.update(numero_de_cliente=client, mcomisiones=value if client == 1 else '', mcuentas_saldo=1000000001)
                writer.writerow(row)
        stored = StoredFile(path, sha256_file(path), path.stat().st_size)
        meta = metadata_hash(None)
        self.registry.start(attempt, 202001, 'start', 'code', 'config', None)
        self.registry.identify(attempt, stored, meta, 'now')
        self.registry.finish(attempt, Status.RECEIVED, 'now')
        receipt = Receipt(attempt, 202001, Status.RECEIVED, stored, meta, 'start')
        report = ValidationReport(202001, self.schema.version, self.schema.sha256,
                                  stored.sha256, rows=2, unique_clients=2, metadata_sha256=meta)
        return receipt, report

    def query(self, sql):
        with duckdb.connect(str(self.path), read_only=True) as db:
            return db.execute(sql).fetchall()

    def assert_empty(self):
        self.assertEqual(self.query('SELECT COUNT(*) FROM core.clientes_mes'), [(0,)])
        self.assertEqual(self.query('SELECT COUNT(*) FROM ops.ingestions'), [(0,)])
        self.assertEqual(self.registry.latest_attempt(202001)['status'], Status.RECEIVED)
        self.assertEqual(list(self.root.glob('.ingestion-*')), [])

    def test_bulk_load_preserves_null_zero_precision_bigint_and_inferred_month(self):
        result = self.ingestor.load(*self.prepared())
        self.assertEqual((result.rows, result.status), (2, 'INGESTED'))
        self.assertEqual(self.query('SELECT foto_mes,numero_de_cliente,mcomisiones,mcuentas_saldo '
                                    'FROM core.clientes_mes ORDER BY numero_de_cliente'),
                         [(202001, 1, 0., 1000000001.), (202001, 9000000000000, None, 1000000001.)])
        self.assertEqual(self.registry.latest_attempt(202001)['status'], Status.INGESTED)
        self.assertIsNone(self.registry.publication(202001))

    def test_identical_replay_does_not_duplicate(self):
        receipt, report = self.prepared()
        self.ingestor.load(receipt, report)
        result = self.ingestor.load(receipt, report)
        self.assertEqual((result.rows, result.status), (2, 'ALREADY_INGESTED'))
        self.assertEqual(self.query('SELECT COUNT(*) FROM core.clientes_mes'), [(2,)])

    def test_changed_month_or_code_is_not_replaced(self):
        self.ingestor.load(*self.prepared())
        other, report = self.prepared('b', value=9)
        with self.assertRaises(IngestionConflict):
            self.ingestor.load(other, report)
        other, report = self.prepared('c')
        with duckdb.connect(str(self.path)) as db:
            db.execute("UPDATE ops.attempts SET code_version='v2' WHERE attempt_id='c'")
        with self.assertRaises(IngestionConflict):
            self.ingestor.load(other, report)
        self.assertEqual(self.query('SELECT mcomisiones FROM core.clientes_mes WHERE numero_de_cliente=1'), [(0.,)])

    def test_duplicate_key_reverts_header_data_and_state(self):
        with self.assertRaises(duckdb.ConstraintException):
            self.ingestor.load(*self.prepared(duplicate=True))
        self.assert_empty()

    def test_read_failure_reverts_header_and_cleans_temporary_csv(self):
        receipt, report = self.prepared()
        def interrupted(*args):
            yield (202001, 1, *([1.] * len(self.schema.numeric_columns)))
            raise OSError('read interrupted')
        with patch('churn_pipeline.ingestion.duckdb.read_rows', side_effect=interrupted), self.assertRaises(OSError):
            self.ingestor.load(receipt, report)
        self.assert_empty()

    def test_change_after_bulk_insert_reverts_data_header_and_state(self):
        receipt, report = self.prepared()
        with patch('churn_pipeline.ingestion.duckdb.sha256_file', side_effect=[receipt.original.sha256, 'changed']), self.assertRaises(SourceChanged):
            self.ingestor.load(receipt, report)
        self.assert_empty()

    def test_validation_count_and_unregistered_attempt_are_rejected(self):
        receipt, report = self.prepared()
        for bad in (replace(report, rows=3, unique_clients=3), replace(report, schema_sha256='other')):
            with self.assertRaises(IngestionError):
                self.ingestor.load(receipt, bad)
        with self.assertRaises(IngestionError):
            self.ingestor.load(replace(receipt, attempt_id='missing'), report)
        self.assert_empty()

    def test_physical_schema_change_requires_migration(self):
        with self.assertRaises(SchemaError):
            DuckDBIngestor(self.path, replace(self.schema, numeric_columns=self.schema.numeric_columns[:-1]))
