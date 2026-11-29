from contextlib import nullcontext, redirect_stderr, redirect_stdout
from dataclasses import replace
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from churn_pipeline.cli import main
from churn_pipeline.reception.domain import (
    Busy, Conflict, InvalidInput, OutOfOrder, Publication, Receipt,
    ReconciliationRequired, SourceChanged, Status, StoredFile,
)


class CLITests(unittest.TestCase):
    def setUp(self):
        self.stdout, self.stderr = io.StringIO(), io.StringIO()
        self.receipt = Receipt("attempt", 202001, Status.RECEIVED,
                               StoredFile(Path("raw/original.csv"), "hash", 10),
                               "metadata-hash", "start", Path("input/202001.csv"))
        self.service = MagicMock()
        self.service.session.side_effect = lambda *args: nullcontext(self.receipt)
        self.factory = patch("churn_pipeline.cli.build_reception", return_value=self.service).start()
        self.addCleanup(patch.stopall)

    def invoke(self, args):
        with redirect_stdout(self.stdout), redirect_stderr(self.stderr):
            return main(args)

    def test_receive_emits_json_and_does_not_claim_campaign(self):
        self.assertEqual(self.invoke(["recibir", "inbox/202001.csv", "--root", "run"]), 0)
        data = json.loads(self.stdout.getvalue())
        self.assertEqual(data["status"], "RECEIVED")
        self.assertEqual(data["input_path"], str(Path("input/202001.csv")))
        self.assertFalse(data["campaign_generated"])
        self.factory.assert_called_once_with(Path("run"))
        self.service.session.assert_called_once_with(Path("inbox/202001.csv"), None)
        self.assertEqual(self.stderr.getvalue(), "")

    def test_replay_emits_original_publication(self):
        pub = Publication(202001, "hash", "metadata", "old", "first", "end", "campaign")
        self.receipt = replace(self.receipt, status=Status.ALREADY_PUBLISHED, publication=pub)
        self.assertEqual(self.invoke(["recibir", "inbox/202001.csv"]), 0)
        self.assertEqual(json.loads(self.stdout.getvalue())["publication"]["reference"], "campaign")

    def test_expected_failures_have_distinct_exit_codes(self):
        cases = [(InvalidInput("bad"), 2), (OutOfOrder("old"), 2),
                 (Busy("active"), 3), (Conflict("changed"), 4),
                 (ReconciliationRequired("pending"), 5), (OSError("disk"), 1),
                 (sqlite3.OperationalError("db"), 1), (SourceChanged("source"), 1)]
        for error, code in cases:
            with self.subTest(error=type(error).__name__):
                self.stdout.seek(0); self.stdout.truncate()
                self.stderr.seek(0); self.stderr.truncate()
                self.service.session.side_effect = error
                self.assertEqual(self.invoke(["recibir", "202001.csv"]), code)
                self.assertEqual(json.loads(self.stderr.getvalue())["error"], str(error))
                self.assertEqual(self.stdout.getvalue(), "")

    def test_help_does_not_initialize_runtime(self):
        with self.assertRaises(SystemExit) as result:
            self.invoke(["--help"])
        self.assertEqual(result.exception.code, 0)
        self.factory.assert_not_called()

    def test_missing_subcommand_returns_usage_error(self):
        with self.assertRaises(SystemExit) as result:
            self.invoke([])
        self.assertEqual(result.exception.code, 2)
        self.factory.assert_not_called()

    def test_metadata_is_read_and_passed_to_service(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "metadata.json"
            path.write_text('{"complete_population": true}', encoding="utf-8")
            self.assertEqual(self.invoke(["recibir", "202001.csv", "--metadata", str(path)]), 0)
        self.service.session.assert_called_once_with(Path("202001.csv"), {"complete_population": True})

    def test_invalid_metadata_does_not_initialize_runtime(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "metadata.json"
            for value in ("not-json", "[]", "null", '{"value": NaN}'):
                with self.subTest(value=value):
                    self.stderr.seek(0); self.stderr.truncate()
                    path.write_text(value, encoding="utf-8")
                    self.assertEqual(self.invoke(["recibir", "202001.csv", "--metadata", str(path)]), 2)
        self.factory.assert_not_called()

    def test_interrupt_returns_130(self):
        self.service.session.side_effect = KeyboardInterrupt()
        self.assertEqual(self.invoke(["recibir", "202001.csv"]), 130)
        self.assertEqual(json.loads(self.stderr.getvalue())["status"], "INTERRUPTED")