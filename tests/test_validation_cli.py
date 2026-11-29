from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from churn_pipeline.cli import main
from churn_pipeline.validation.report import Issue, ValidationReport
from churn_pipeline.validation.schema import SchemaError


class ValidationCLITests(unittest.TestCase):
    def setUp(self):
        self.stdout, self.stderr = io.StringIO(), io.StringIO()
        self.schema = patch("churn_pipeline.cli.load_schema").start()
        self.validate = patch("churn_pipeline.cli.validate_csv").start()
        self.writer = patch("churn_pipeline.cli.write_report").start()
        self.reception = patch("churn_pipeline.cli.build_reception").start()
        self.addCleanup(patch.stopall)
        self.report = ValidationReport(202001, "v", "hash", rows=1)
        self.validate.return_value = self.report

    def invoke(self, *args):
        with redirect_stdout(self.stdout), redirect_stderr(self.stderr):
            return main(["validar", *args])

    def test_cli_validates_without_reception_or_monthly_state_changes(self):
        self.assertEqual(self.invoke("202001.csv"), 0)
        data = json.loads(self.stdout.getvalue())
        self.assertEqual(data["stage"], "validation")
        self.assertFalse(data["monthly_state_changed"])
        self.reception.assert_not_called()
        self.writer.assert_not_called()

    def test_blocking_validation_returns_six_and_can_save_report(self):
        self.report.issues = [Issue("INVALID_CLIENT_ID", "ERROR")]
        self.assertEqual(self.invoke("202001.csv", "--report", "reports/v.json"), 6)
        self.writer.assert_called_once_with(Path("reports/v.json"), self.report)
        self.assertEqual(json.loads(self.stdout.getvalue())["status"], "INVALID")

    def test_archived_original_accepts_explicit_expected_month(self):
        self.assertEqual(self.invoke("raw/attempt/original.csv", "--month", "202001"), 0)
        self.assertEqual(self.validate.call_args.args[1], 202001)

    def test_report_may_not_overwrite_input_or_schema(self):
        for destination in ("202001.csv", "config/validation.json"):
            with self.subTest(destination=destination):
                self.assertEqual(self.invoke("202001.csv", "--report", destination), 2)
        self.validate.assert_not_called()
        self.writer.assert_not_called()

    def test_invalid_schema_returns_configuration_error(self):
        self.schema.side_effect = SchemaError("bad contract")
        self.assertEqual(self.invoke("202001.csv"), 2)
        self.assertEqual(json.loads(self.stderr.getvalue())["status"], "REJECTED")
