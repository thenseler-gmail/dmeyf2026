import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from churn_pipeline.validation.report import Issue, Issues, ValidationReport, write_report


class ReportTests(unittest.TestCase):
    def test_error_samples_are_bounded_and_aggregated(self):
        issues = Issues()
        for line in range(100):
            issues.add("INVALID_NUMERIC", column="a", line=line)
        issue = issues.result()[0]
        self.assertEqual(issue.count, 100)
        self.assertEqual(len(issue.sample_lines), 5)

    def test_atomic_report_preserves_previous_if_replace_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "validation.json"
            path.write_text("old", encoding="utf-8")
            with patch("churn_pipeline.validation.report.os.replace", side_effect=OSError("disk")):
                with self.assertRaises(OSError):
                    write_report(path, ValidationReport(202001, "v", "hash"))
            self.assertEqual(path.read_text(), "old")
            self.assertEqual(len(list(path.parent.iterdir())), 1)

    def test_written_json_has_explicit_validation_status(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "validation.json"
            report = ValidationReport(202001, "v", "hash", issues=[Issue("EMPTY", "ERROR")])
            write_report(path, report)
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data["status"], "INVALID")
            self.assertFalse(data["passed"])
