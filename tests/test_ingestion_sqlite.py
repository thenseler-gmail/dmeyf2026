from dataclasses import replace
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from churn_pipeline.ingestion import IngestionConflict, IngestionError, SQLiteIngestor
from churn_pipeline.reception import SQLiteRegistry
from churn_pipeline.reception.domain import Receipt, SourceChanged, Status, StoredFile, metadata_hash
from churn_pipeline.reception.files import sha256_file
from churn_pipeline.validation import Schema, SchemaError
from churn_pipeline.validation.report import Issue, ValidationReport


class SQLiteIngestionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.db_path = self.root / "state.sqlite3"
        self.registry = SQLiteRegistry(self.db_path)
        self.schema = Schema(("m", "c"))
        self.ingestor = SQLiteIngestor(self.db_path, self.schema, batch_size=1)

    def prepared(self, attempt="a", content="numero_de_cliente,m,c\n1,0,2\n2,,3\n"):
        source = self.root / f"{attempt}.csv"
        source.write_text(content, encoding="utf-8")
        stored = StoredFile(source, sha256_file(source), source.stat().st_size)
        meta = metadata_hash(None)
        self.registry.start(attempt, 202001, "start", "code", "config", None)
        self.registry.identify(attempt, stored, meta, "now")
        self.registry.finish(attempt, Status.RECEIVED, "now")
        receipt = Receipt(attempt, 202001, Status.RECEIVED, stored, meta, "start")
        report = ValidationReport(202001, self.schema.version, self.schema.sha256,
                                  stored.sha256, rows=2, unique_clients=2, metadata_sha256=meta)
        return receipt, report

    def query(self, sql):
        with closing(sqlite3.connect(self.db_path)) as db:
            return db.execute(sql).fetchall()

    def test_load_preserves_zero_null_types_and_updates_state_in_same_db(self):
        receipt, report = self.prepared()
        result = self.ingestor.load(receipt, report)
        self.assertEqual(result.status, "INGESTED")
        self.assertEqual(self.query("SELECT foto_mes,numero_de_cliente,m,c FROM clientes_mes ORDER BY numero_de_cliente"),
                         [(202001, 1, 0.0, 2.0), (202001, 2, None, 3.0)])
        self.assertEqual(self.registry.latest_attempt(202001)["status"], Status.INGESTED)
        self.assertIsNone(self.registry.publication(202001))

    def test_identical_replay_does_not_duplicate(self):
        receipt, report = self.prepared()
        self.ingestor.load(receipt, report)
        result = self.ingestor.load(receipt, report)
        self.assertEqual((result.status, result.rows), ("ALREADY_INGESTED", 2))
        self.assertEqual(self.query("SELECT COUNT(*) FROM ingestions"), [(1,)])
        self.assertEqual(self.query("SELECT COUNT(*) FROM clientes_mes"), [(2,)])

    def test_new_attempt_with_changed_input_does_not_replace_existing_month(self):
        receipt, report = self.prepared()
        self.ingestor.load(receipt, report)
        other, other_report = self.prepared("b", "numero_de_cliente,m,c\n1,9,2\n2,,3\n")
        with self.assertRaises(IngestionConflict):
            self.ingestor.load(other, other_report)
        self.assertEqual(self.query("SELECT m FROM clientes_mes WHERE numero_de_cliente=1"), [(0.0,)])

    def test_failure_after_first_batch_rolls_back_rows_header_and_attempt_state(self):
        receipt, report = self.prepared()
        def interrupted(*args):
            yield (202001, 1, 0.0, 2.0)
            raise OSError("read interrupted")
        with patch("churn_pipeline.ingestion.sqlite.read_rows", side_effect=interrupted):
            with self.assertRaises(OSError):
                self.ingestor.load(receipt, report)
        self.assertEqual(self.query("SELECT COUNT(*) FROM clientes_mes"), [(0,)])
        self.assertEqual(self.query("SELECT COUNT(*) FROM ingestions"), [(0,)])
        self.assertEqual(self.registry.latest_attempt(202001)["status"], Status.RECEIVED)

    def test_duplicate_key_rolls_back_entire_month(self):
        receipt, report = self.prepared(content="numero_de_cliente,m,c\n1,0,2\n1,1,3\n")
        with self.assertRaises(sqlite3.IntegrityError):
            self.ingestor.load(receipt, report)
        self.assertEqual(self.query("SELECT COUNT(*) FROM clientes_mes"), [(0,)])
        self.assertEqual(self.query("SELECT COUNT(*) FROM ingestions"), [(0,)])

    def test_rejected_report_wrong_schema_and_count_do_not_commit(self):
        receipt, report = self.prepared()
        for invalid in (replace(report, issues=[Issue("BAD", "ERROR")]),
                        replace(report, schema_sha256="other"),
                        replace(report, rows=3, unique_clients=3)):
            with self.subTest(invalid=invalid), self.assertRaises(IngestionError):
                self.ingestor.load(receipt, invalid)
        self.assertEqual(self.query("SELECT COUNT(*) FROM clientes_mes"), [(0,)])

    def test_file_change_after_validation_is_rejected(self):
        receipt, report = self.prepared()
        receipt.original.path.write_text("changed", encoding="utf-8")
        with self.assertRaises(SourceChanged):
            self.ingestor.load(receipt, report)
        self.assertEqual(self.query("SELECT COUNT(*) FROM ingestions"), [(0,)])

    def test_schema_migration_and_unregistered_attempt_require_explicit_action(self):
        receipt, report = self.prepared()
        with self.assertRaises(SchemaError):
            SQLiteIngestor(self.db_path, Schema(("m", "c", "new")))
        with self.assertRaises(IngestionError):
            self.ingestor.load(replace(receipt, attempt_id="unregistered"), report)

    def test_new_code_version_cannot_silently_reuse_loaded_month(self):
        receipt, report = self.prepared()
        self.ingestor.load(receipt, report)
        other, other_report = self.prepared("b")
        with closing(sqlite3.connect(self.db_path)) as db, db:
            db.execute("UPDATE attempts SET code_version='new' WHERE attempt_id='b'")
        with self.assertRaises(IngestionConflict):
            self.ingestor.load(other, other_report)
