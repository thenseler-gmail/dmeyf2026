from contextlib import contextmanager, nullcontext
from pathlib import Path
import unittest
from unittest.mock import MagicMock

from churn_pipeline.reception.domain import (
    Busy, Conflict, InvalidInput, Publication, ReconciliationRequired,
    Status, StoredFile, metadata_hash,
)
from churn_pipeline.reception.service import Reception


class ReceptionTests(unittest.TestCase):
    def setUp(self):
        self.files, self.registry, self.lock = MagicMock(), MagicMock(), MagicMock()
        self.lock.hold.side_effect = lambda: nullcontext()
        self.registry.latest_attempt.return_value = None
        self.registry.pending_attempt.return_value = None
        self.registry.publication.return_value = None
        self.registry.last_published_month.return_value = None
        self.registry.first_arrival.return_value = "first-arrival"
        self.files.archive.return_value = StoredFile(Path("raw/attempt/original.csv"), "hash", 10)
        self.files.expose.return_value = Path("input/202001.csv")
        self.service = Reception(self.files, self.registry, self.lock,
                                 code_version="commit", config_version="cfg", clock=lambda: "now")

    def published(self):
        return Publication(202001, "hash", metadata_hash(None), "old", "first", "end", "campaign")

    def test_new_file_returns_context_without_publishing(self):
        with self.service.session("202001.csv") as receipt:
            self.assertEqual(receipt.status, Status.RECEIVED)
            self.assertEqual(receipt.first_arrival_at, "first-arrival")
            self.registry.record_publication.assert_not_called()
        self.registry.start.assert_called_once()
        self.registry.identify.assert_called_once()
        self.files.expose.assert_called_once()

    def test_lock_remains_held_during_downstream_work(self):
        events = []
        @contextmanager
        def hold():
            events.append("locked")
            try:
                yield
            finally:
                events.append("released")
        self.lock.hold.side_effect = hold
        with self.service.session("202001.csv"):
            self.assertEqual(events, ["locked"])
        self.assertEqual(events, ["locked", "released"])

    def test_published_replay_does_not_overwrite_input(self):
        self.registry.publication.return_value = self.published()
        with self.service.session("202001.csv") as receipt:
            self.assertEqual(receipt.status, Status.ALREADY_PUBLISHED)
            self.assertEqual(receipt.first_arrival_at, "first")
            self.assertEqual(receipt.publication.reference, "campaign")
        self.files.expose.assert_not_called()

    def test_conflict_keeps_original_and_does_not_advance(self):
        self.registry.publication.return_value = self.published()
        self.files.archive.return_value = StoredFile(Path("raw/other.csv"), "changed", 12)
        with self.assertRaises(Conflict):
            with self.service.session("202001.csv"):
                self.fail("No debe avanzar")
        self.files.expose.assert_not_called()
        self.assertEqual(self.registry.finish.call_args.args[1], Status.CONFLICT)

    def test_invalid_filename_records_rejection_without_copy(self):
        with self.assertRaises(InvalidInput):
            with self.service.session("202013.csv"):
                pass
        self.files.archive.assert_not_called()
        self.assertEqual(self.registry.finish.call_args.args[1], Status.REJECTED)

    def test_copy_failure_records_failed_attempt(self):
        self.files.archive.side_effect = OSError("disk full")
        with self.assertRaises(OSError):
            with self.service.session("202001.csv"):
                pass
        self.files.expose.assert_not_called()
        self.assertEqual(self.registry.finish.call_args.args[1], Status.FAILED)

    def test_busy_does_not_start_attempt(self):
        self.lock.hold.side_effect = Busy("active")
        with self.assertRaises(Busy):
            with self.service.session("202001.csv"):
                pass
        self.registry.start.assert_not_called()

    def test_inconclusive_attempt_blocks_until_reconciliation(self):
        for status in (Status.RECEIVING, Status.RECEIVED):
            with self.subTest(status=status):
                self.registry.latest_attempt.return_value = {"attempt_id": "old", "status": status}
                self.registry.pending_attempt.return_value = {"attempt_id": "old", "status": status}
                with self.assertRaises(ReconciliationRequired):
                    with self.service.session("202001.csv"):
                        pass
        self.files.expose.assert_not_called()

    def test_recent_failure_does_not_hide_older_pending_attempt(self):
        self.registry.latest_attempt.return_value = {"attempt_id": "new", "status": Status.FAILED}
        self.registry.pending_attempt.return_value = {"attempt_id": "old", "status": Status.RECEIVED}
        with self.assertRaises(ReconciliationRequired):
            with self.service.session("202001.csv"):
                pass
        self.files.expose.assert_not_called()

    def test_failed_attempt_can_retry_and_links_previous(self):
        self.registry.latest_attempt.return_value = {"attempt_id": "old", "status": Status.FAILED}
        with self.service.session("202001.csv") as receipt:
            self.assertEqual(receipt.first_arrival_at, "first-arrival")
        self.assertEqual(self.registry.start.call_args.args[-1], "old")

    def test_downstream_failure_is_recorded_and_propagated(self):
        with self.assertRaisesRegex(RuntimeError, "features failed"):
            with self.service.session("202001.csv"):
                raise RuntimeError("features failed")
        self.assertEqual(self.registry.finish.call_args.args[1], Status.FAILED)

    def test_downstream_error_does_not_unpublish_committed_campaign(self):
        self.registry.publication.side_effect = [None, self.published()]
        with self.assertRaises(RuntimeError):
            with self.service.session("202001.csv"):
                raise RuntimeError("receipt failed after publication")
        self.assertEqual(self.registry.finish.call_args.args[1], Status.RECEIVED)

    def test_empty_version_is_rejected(self):
        with self.assertRaises(ValueError):
            Reception(self.files, self.registry, self.lock, code_version="", config_version="cfg")
