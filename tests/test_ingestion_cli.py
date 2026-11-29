from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from churn_pipeline.cli import main
from churn_pipeline.ingestion import IngestionConflict, IngestionResult
from churn_pipeline.pipeline import IngestionOutcome, ValidationOutcome, ValidationRejected
from churn_pipeline.reception.domain import Receipt, Status, StoredFile
from churn_pipeline.validation.report import Issue, ValidationReport


class IngestionCLITests(unittest.TestCase):
    def setUp(self):
        self.stdout, self.stderr = io.StringIO(), io.StringIO()
        self.schema = patch("churn_pipeline.cli.load_schema").start()
        self.reception = patch("churn_pipeline.cli.build_reception").start()
        self.ingestor = patch("churn_pipeline.cli.build_ingestor").start()
        self.run = patch("churn_pipeline.cli.receive_validate_and_ingest").start()
        self.addCleanup(patch.stopall)
        receipt = Receipt("a", 202001, Status.RECEIVED, StoredFile(Path("raw/a.csv"), "hash", 10), "meta", "start")
        self.report = ValidationReport(202001, "v", "schema")
        self.run.return_value = IngestionOutcome(ValidationOutcome(receipt, self.report, Path("raw/validation.json")),
                                                IngestionResult(202001, 2, "INGESTED", "a"))

    def invoke(self):
        with redirect_stdout(self.stdout), redirect_stderr(self.stderr):
            return main(["cargar", "inbox/202001.csv", "--root", "runtime"])

    def test_cli_wires_three_nodes_without_claiming_campaign(self):
        self.assertEqual(self.invoke(), 0)
        data = json.loads(self.stdout.getvalue())
        self.assertEqual(data["ingestion"]["status"], "INGESTED")
        self.assertFalse(data["campaign_generated"])
        self.reception.assert_called_once_with(Path("runtime"), schema=self.schema.return_value)
        self.ingestor.assert_called_once_with(Path("runtime"), self.schema.return_value)

    def test_conflicting_load_returns_four(self):
        self.run.side_effect = IngestionConflict("different input")
        self.assertEqual(self.invoke(), 4)
        self.assertEqual(json.loads(self.stderr.getvalue())["status"], "CONFLICT")

    def test_rejected_validation_returns_six(self):
        self.report.issues = [Issue("TARGET_IN_INPUT", "ERROR")]
        self.run.side_effect = ValidationRejected(self.report, Path("report.json"))
        self.assertEqual(self.invoke(), 6)
        self.assertEqual(json.loads(self.stderr.getvalue())["status"], "INVALID")
