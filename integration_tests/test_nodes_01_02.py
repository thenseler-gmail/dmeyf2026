"""Nodos 01 y 02 con CSV, filesystem, lock y SQLite reales, sin mocks."""

import csv
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from churn_pipeline.pipeline import ValidationRejected, receive_and_validate, validate_received
from churn_pipeline.reception import FileLock, FileStore, Reception, SQLiteRegistry
from churn_pipeline.reception.domain import Busy, ReconciliationRequired, SourceChanged, Status
from churn_pipeline.validation import load_schema


class ReceptionValidationIntegrationTests(unittest.TestCase):
    registry_type = SQLiteRegistry
    registry_filename = "registry.sqlite3"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.schema = load_schema(Path(__file__).resolve().parents[1] / "config" / "validation.json")
        self.registry_path = self.root / "state" / self.registry_filename
        self.registry = self.registry_type(self.registry_path)
        self.lock_path = self.root / "state" / "operation.lock"
        self.reception = Reception(FileStore(self.root), self.registry, FileLock(self.lock_path),
                                   code_version="integration-test", config_version=self.schema.sha256)
        self.source = self.root / "inbox" / "202001.csv"
        self.source.parent.mkdir()
        self.metadata = {"complete_population": True}

    def write_input(self, *, target=False, duplicate=False):
        fields = ["numero_de_cliente", "foto_mes", *self.schema.numeric_columns]
        if target:
            fields.append("clase_ternaria")
        with self.source.open("w", encoding="utf-8", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=fields)
            writer.writeheader()
            for client in (1, 1 if duplicate else 2):
                row = {column: client * 10 for column in self.schema.numeric_columns}
                row.update(numero_de_cliente=client, foto_mes=202001)
                if target:
                    row["clase_ternaria"] = "CONTINUA"
                writer.writerow(row)
        return self.source.read_bytes()

    def run_nodes(self):
        return receive_and_validate(self.reception, self.source, self.schema, metadata=self.metadata)

    def test_valid_input_preserves_hashes_and_persists_report_without_publishing(self):
        original = self.write_input()
        outcome = self.run_nodes()
        self.assertTrue(outcome.report.passed)
        self.assertEqual((outcome.report.rows, outcome.report.unique_clients), (2, 2))
        self.assertEqual(outcome.receipt.original.path.read_bytes(), original)
        self.assertEqual(outcome.receipt.input_path.read_bytes(), original)
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(outcome.report.input_sha256, hashlib.sha256(original).hexdigest())
        self.assertEqual(outcome.report.input_sha256, outcome.receipt.original.sha256)
        self.assertEqual(outcome.report.metadata_sha256, outcome.receipt.metadata_sha256)
        saved = json.loads(outcome.report_path.read_text(encoding="utf-8"))
        self.assertTrue(saved["passed"])
        self.assertEqual(saved["schema_sha256"], self.schema.sha256)
        reopened = self.registry_type(self.registry_path)
        self.assertEqual(reopened.latest_attempt(202001)["status"], Status.RECEIVED)
        self.assertIsNone(reopened.publication(202001))
        self.assertIsNone(reopened.last_published_month())
        self.assertFalse((self.root / "output").exists())

    def test_invalid_input_records_failure_and_keeps_rejected_report(self):
        original = self.write_input(target=True)
        with self.assertRaises(ValidationRejected) as error:
            self.run_nodes()
        saved = json.loads(error.exception.report_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["status"], "INVALID")
        self.assertIn("TARGET_IN_INPUT", {issue["code"] for issue in saved["issues"]})
        row = self.registry.latest_attempt(202001)
        self.assertEqual(row["status"], Status.FAILED)
        self.assertIn("ValidationRejected", row["error"])
        self.assertEqual(Path(row["original_path"]).read_bytes(), original)
        self.assertIsNone(self.registry.publication(202001))
        with FileLock(self.lock_path).hold():
            pass

    def test_corrected_retry_keeps_first_arrival_and_both_originals(self):
        rejected = self.write_input(duplicate=True)
        with self.assertRaises(ValidationRejected):
            self.run_nodes()
        first = self.registry.latest_attempt(202001)
        first_report = Path(first["original_path"]).parent / "validation.json"
        corrected = self.write_input()
        outcome = self.run_nodes()
        second = self.registry.latest_attempt(202001)
        self.assertNotEqual(second["attempt_id"], first["attempt_id"])
        self.assertEqual(second["previous_attempt_id"], first["attempt_id"])
        self.assertEqual(second["first_arrival_at"], first["first_arrival_at"])
        self.assertEqual(outcome.receipt.first_arrival_at, first["first_arrival_at"])
        self.assertEqual(Path(first["original_path"]).read_bytes(), rejected)
        self.assertEqual(outcome.receipt.original.path.read_bytes(), corrected)
        self.assertEqual(outcome.receipt.input_path.read_bytes(), corrected)
        self.assertEqual(json.loads(first_report.read_text())["status"], "INVALID")
        self.assertTrue(outcome.report.passed)
        self.assertIsNone(self.registry.publication(202001))

    def test_second_run_after_partial_success_requires_reconciliation(self):
        self.write_input()
        first = self.run_nodes()
        with self.assertRaises(ReconciliationRequired):
            self.run_nodes()
        self.assertTrue(json.loads(first.report_path.read_text())["passed"])
        self.assertEqual(self.registry.latest_attempt(202001)["status"], Status.RECONCILIATION_REQUIRED)
        self.assertIsNone(self.registry.publication(202001))

    def test_concurrent_execution_is_rejected_before_starting_attempt(self):
        self.write_input()
        with FileLock(self.lock_path).hold():
            with self.assertRaises(Busy):
                self.run_nodes()
        self.assertIsNone(self.registry.latest_attempt(202001))
        self.assertFalse((self.root / "raw").exists())

    def test_original_modified_between_nodes_fails_closed(self):
        self.write_input()
        with self.assertRaises(SourceChanged):
            with self.reception.session(self.source, self.metadata) as receipt:
                content = receipt.original.path.read_text(encoding="utf-8")
                receipt.original.path.write_text(content.replace("10", "11"), encoding="utf-8")
                validate_received(receipt, self.schema, metadata=self.metadata)
        self.assertEqual(self.registry.latest_attempt(202001)["status"], Status.FAILED)
        self.assertIsNone(self.registry.publication(202001))