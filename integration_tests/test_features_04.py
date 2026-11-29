"""Carga real 01–03 seguida de features SQL 04, sin mocks."""

from contextlib import closing, redirect_stderr, redirect_stdout
import csv
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from churn_pipeline.cli import main


class FeatureIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project = Path(__file__).resolve().parents[1]
        self.fixture = json.loads((self.project / "tests/fixtures/features_b0_golden.json").read_text(encoding="utf-8"))
        self.plan_path = self.project / "config/features_b0.json"
        self.schema_path = self.project / "config/validation.json"
        (self.root / "inbox").mkdir()

    def command(self, arguments):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(arguments)
        return code, json.loads(out.getvalue() or err.getvalue())

    def load_month(self, month):
        rows = [row for row in self.fixture["input_rows"] if row["foto_mes"] == month]
        path = self.root / "inbox" / f"{month}.csv"
        with path.open("w", newline="", encoding="utf-8") as source:
            writer = csv.DictWriter(source, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        code, result = self.command(["cargar", str(path), "--root", str(self.root), "--schema", str(self.schema_path)])
        self.assertEqual(code, 0, result)

    def features(self, *extra):
        return self.command(["features", "202001", "--root", str(self.root), "--plan", str(self.plan_path), *extra])

    def test_bootstrap_and_current_month_produce_exact_reference_matrix(self):
        for month in (201911, 201912, 202001):
            self.load_month(month)
        code, summary = self.features("--export-csv")
        self.assertEqual(code, 0, summary)
        self.assertEqual((summary["rows"], summary["feature_count"]), (3, 634))
        with Path(summary["output"]).open(newline="", encoding="utf-8") as source:
            rows = list(csv.reader(source))
        self.assertEqual(rows[0][1:], self.fixture["columns"])
        actual = [[None if value == "" else float(value) for value in row[1:]] for row in rows[1:]]
        self.assertEqual(actual, self.fixture["expected"])
        self.assertTrue(Path(summary["report_path"]).is_file())
        with closing(sqlite3.connect(self.root / "state/registry.sqlite3")) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM publications").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT DISTINCT status FROM attempts").fetchall(), [("INGESTED",)])

    def test_missing_bootstrap_blocks_until_explicit_partial_override(self):
        self.load_month(202001)
        code, result = self.features()
        self.assertEqual(code, 7)
        self.assertEqual(result["status"], "HISTORY_MISSING")
        code, partial = self.features("--allow-missing-history")
        self.assertEqual(code, 0)
        self.assertEqual(partial["missing_history_months"], [201912, 201911])
        self.assertTrue(partial["partial_history_allowed"])
        self.assertFalse(partial["campaign_generated"])
