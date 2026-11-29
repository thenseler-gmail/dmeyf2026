from contextlib import nullcontext, redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from churn_pipeline.cli import main
from churn_pipeline.features import HistoryMissing


class FeatureCLITests(unittest.TestCase):
    def setUp(self):
        self.out, self.err = io.StringIO(), io.StringIO()
        self.plan = patch("churn_pipeline.cli.load_plan").start()
        self.plan.return_value.sha256 = "plan-hash"
        self.reader = patch("churn_pipeline.cli.FeatureReader").start()
        self.reader.return_value.calculate.return_value = {"rows": 2, "feature_count": 634}
        self.lock = patch("churn_pipeline.cli.FileLock").start()
        self.lock.return_value.hold.side_effect = lambda: nullcontext()
        self.writer = patch("churn_pipeline.cli.write_report").start()
        self.reception = patch("churn_pipeline.cli.build_reception").start()
        self.addCleanup(patch.stopall)

    def invoke(self, *options):
        with redirect_stdout(self.out), redirect_stderr(self.err):
            return main(["features", "202001", "--root", "runtime", *options])

    def test_features_does_not_receive_or_ingest_new_input(self):
        self.assertEqual(self.invoke(), 0)
        self.reception.assert_not_called()
        self.assertIsNone(self.reader.return_value.calculate.call_args.kwargs["output"])
        self.assertEqual(json.loads(self.out.getvalue())["feature_count"], 634)
        self.writer.assert_called_once()

    def test_missing_history_returns_seven_without_writing_report(self):
        self.reader.return_value.calculate.side_effect = HistoryMissing("201912")
        self.assertEqual(self.invoke(), 7)
        self.assertEqual(json.loads(self.err.getvalue())["status"], "HISTORY_MISSING")
        self.writer.assert_not_called()

    def test_export_path_is_inside_artifacts_and_partial_flag_is_explicit(self):
        self.assertEqual(self.invoke("--export-csv", "--allow-missing-history"), 0)
        kwargs = self.reader.return_value.calculate.call_args.kwargs
        self.assertEqual(kwargs["output"], Path("runtime").resolve() / "artifacts/features/plan-hash/202001.csv")
        self.assertTrue(kwargs["allow_missing_history"])
