from dataclasses import replace
from pathlib import Path
import sqlite3
import tempfile
import unittest

from churn_pipeline.reception.domain import Receipt, Status, StoredFile
from churn_pipeline.reception.registry import SQLiteRegistry


class RegistryTests(unittest.TestCase):
    registry_type = SQLiteRegistry
    integrity_error = sqlite3.IntegrityError

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "registry.sqlite3"
        self.registry = self.registry_type(self.path)
        self.original = StoredFile(Path("raw/original.csv"), "hash", 10)

    def received(self, attempt="a", month=202001, started="2026-11-29T10:00:00+00:00"):
        self.registry.start(attempt, month, started, "code", "config", None)
        self.registry.identify(attempt, self.original, "metadata", started)
        self.registry.finish(attempt, Status.RECEIVED, started, input_path=Path("input/x.csv"))
        return Receipt(attempt, month, Status.RECEIVED, self.original, "metadata", started)

    def test_attempt_survives_reopening_and_preserves_versions(self):
        self.received()
        row = self.registry_type(self.path).latest_attempt(202001)
        self.assertEqual(row["status"], Status.RECEIVED)
        self.assertEqual(row["sha256"], "hash")
        self.assertEqual((row["code_version"], row["config_version"]), ("code", "config"))
        self.assertIsNone(self.registry.publication(202001))

    def test_retry_preserves_first_arrival(self):
        self.received()
        self.registry.finish("a", Status.FAILED, "2026-11-29T10:02:00+00:00", error="failed")
        self.registry.start("b", 202001, "2026-11-29T10:10:00+00:00", "v2", "cfg", "a")
        self.assertEqual(self.registry.first_arrival(202001), "2026-11-29T10:00:00+00:00")
        self.assertEqual(self.registry.latest_attempt(202001)["previous_attempt_id"], "a")

    def test_pending_lookup_does_not_hide_old_unfinished_attempt(self):
        self.received()
        self.registry.start("b", 202001, "later", "code", "cfg", "a")
        self.registry.finish("b", Status.FAILED, "later", error="copy failed")
        self.assertEqual(self.registry.pending_attempt(202001, "c")["attempt_id"], "a")
        self.registry.finish("a", Status.FAILED, "later", error="reconciled: no publication")
        self.assertIsNone(self.registry.pending_attempt(202001, "c"))

    def test_publication_updates_attempt_atomically(self):
        receipt = self.received()
        self.registry.record_publication(receipt, published_at="later", reference="generation-1")
        published = self.registry.publication(202001)
        self.assertEqual(published.reference, "generation-1")
        self.assertEqual(published.first_arrival_at, receipt.first_arrival_at)
        self.assertEqual(self.registry.latest_attempt(202001)["status"], Status.PUBLISHED)
        self.assertEqual(self.registry.last_published_month(), 202001)

    def test_published_attempt_cannot_be_downgraded(self):
        receipt = self.received()
        self.registry.record_publication(receipt, published_at="later", reference="campaign")
        with self.assertRaises(ValueError):
            self.registry.finish("a", Status.FAILED, "other", error="late error")
        self.assertEqual(self.registry.latest_attempt(202001)["status"], Status.PUBLISHED)

    def test_existing_publication_is_never_replaced(self):
        receipt = self.received()
        self.registry.record_publication(receipt, published_at="later", reference="original")
        second = self.received("b")
        with self.assertRaises(self.integrity_error):
            self.registry.record_publication(second, published_at="other", reference="overwrite")
        self.assertEqual(self.registry.publication(202001).reference, "original")
        self.assertEqual(self.registry.latest_attempt(202001)["status"], Status.RECEIVED)

    def test_failed_or_forged_receipt_cannot_publish(self):
        receipt = self.received()
        forged = replace(receipt, original=replace(self.original, sha256="different"))
        with self.assertRaises(ValueError):
            self.registry.record_publication(forged, published_at="later", reference="x")
        self.registry.finish("a", Status.FAILED, "later", error="failed")
        with self.assertRaises(ValueError):
            self.registry.record_publication(receipt, published_at="later", reference="x")
        self.assertIsNone(self.registry.publication(202001))
