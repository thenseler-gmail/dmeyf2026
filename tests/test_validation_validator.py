import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from churn_pipeline.reception.domain import SourceChanged
from churn_pipeline.validation import Schema, validate_csv
from churn_pipeline.validation.validator import integer_key


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "202001.csv"
        self.schema = Schema(("mcomisiones", "ctrx_quarter"))

    def run_validation(self, text, **kwargs):
        self.path.write_text(text, encoding="utf-8", newline="")
        before = self.path.read_bytes()
        report = validate_csv(self.path, 202001, self.schema, **kwargs)
        self.assertEqual(self.path.read_bytes(), before)
        return report

    @staticmethod
    def codes(report):
        return {issue.code for issue in report.issues}

    def test_valid_rows_are_not_reordered_or_modified(self):
        report = self.run_validation("numero_de_cliente,foto_mes,mcomisiones,ctrx_quarter\n2,202001,-10,0\n1,202001,,2\n")
        self.assertTrue(report.passed)
        self.assertEqual((report.rows, report.unique_clients), (2, 2))
        self.assertEqual(report.profiles["mcomisiones"]["missing_fraction"], .5)
        self.assertEqual(len(report.input_sha256), 64)

    def test_month_from_filename_warns_without_adding_column(self):
        report = self.run_validation("numero_de_cliente,mcomisiones,ctrx_quarter\n1,1,2\n")
        self.assertTrue(report.passed)
        self.assertIn("MONTH_FROM_FILENAME", self.codes(report))

    def test_empty_and_header_only_files_are_rejected(self):
        for text in ("", "numero_de_cliente,mcomisiones,ctrx_quarter\n"):
            with self.subTest(text=text):
                self.assertIn("EMPTY_INPUT", self.codes(self.run_validation(text)))

    def test_missing_required_column_and_duplicate_header_block(self):
        for text, code in (("numero_de_cliente,mcomisiones\n1,1\n", "MISSING_COLUMN"),
                           ("numero_de_cliente,mcomisiones,mcomisiones,ctrx_quarter\n1,1,1,2\n", "DUPLICATE_HEADER")):
            with self.subTest(code=code):
                self.assertIn(code, self.codes(self.run_validation(text)))

    def test_target_detection_is_case_insensitive(self):
        for name in ("clase_ternaria", "TARGET", "Clase_binaria"):
            with self.subTest(name=name):
                report = self.run_validation(f"numero_de_cliente,mcomisiones,ctrx_quarter,{name}\n1,1,2,1\n")
                self.assertIn("TARGET_IN_INPUT", self.codes(report))

    def test_extra_columns_warn_but_are_not_removed(self):
        report = self.run_validation("numero_de_cliente,mcomisiones,ctrx_quarter,extra\n1,1,2,x\n")
        self.assertTrue(report.passed)
        self.assertIn("EXTRA_COLUMN", self.codes(report))

    def test_identical_and_conflicting_duplicates_both_block(self):
        for value, code in (("2", "EXACT_DUPLICATE_CLIENT"), ("9", "CONFLICTING_DUPLICATE_CLIENT")):
            with self.subTest(code=code):
                report = self.run_validation(f"numero_de_cliente,mcomisiones,ctrx_quarter\n1,1,2\n1,1,{value}\n")
                self.assertFalse(report.passed)
                self.assertIn(code, self.codes(report))

    def test_id_validation_does_not_round_large_or_fractional_values(self):
        self.assertEqual(integer_key("9000000000000", 9_000_000_000_000), 9_000_000_000_000)
        for value in ("9000000000000.1", "-1", "nan", "Infinity", "", "1e99999"):
            with self.subTest(value=value):
                self.assertIsNone(integer_key(value, 9_000_000_000_000))

    def test_invalid_id_and_wrong_month_block(self):
        report = self.run_validation("numero_de_cliente,foto_mes,mcomisiones,ctrx_quarter\n1.5,202002,1,2\n")
        self.assertFalse(report.passed)
        self.assertTrue({"INVALID_CLIENT_ID", "WRONG_MONTH"} <= self.codes(report))

    def test_invalid_numeric_is_not_silently_coerced(self):
        for value in ("text", "inf", "-inf", "1e9999"):
            with self.subTest(value=value):
                report = self.run_validation(f"numero_de_cliente,mcomisiones,ctrx_quarter\n1,{value},2\n")
                self.assertIn("INVALID_NUMERIC", self.codes(report))

    def test_all_features_missing_in_a_row_blocks(self):
        report = self.run_validation("numero_de_cliente,mcomisiones,ctrx_quarter\n1,NaN,\n")
        self.assertIn("NO_OBSERVED_FEATURES", self.codes(report))

    def test_malformed_quoting_and_wrong_row_width_block(self):
        for text, code in (("numero_de_cliente,mcomisiones,ctrx_quarter\n1,2\n", "WRONG_FIELD_COUNT"),
                           ('numero_de_cliente,mcomisiones,ctrx_quarter\n1,"unterminated,2\n', "MALFORMED_CSV")):
            with self.subTest(code=code):
                self.assertIn(code, self.codes(self.run_validation(text)))

    def test_bad_encoding_is_reported_as_invalid_csv(self):
        self.path.write_bytes(b"numero_de_cliente,\xff\n")
        report = validate_csv(self.path, 202001, self.schema)
        self.assertFalse(report.passed)
        self.assertIn("MALFORMED_CSV", self.codes(report))

    def test_metadata_stale_is_warning_future_is_error(self):
        text = "numero_de_cliente,mcomisiones,ctrx_quarter\n1,1,2\n"
        stale = self.run_validation(text, metadata={"source_months": {"actividad": 201912}, "complete_population": False})
        self.assertTrue(stale.passed)
        self.assertTrue({"STALE_SOURCE", "INCOMPLETE_POPULATION"} <= self.codes(stale))
        future = self.run_validation(text, metadata={"source_months": {"actividad": 202002}})
        self.assertFalse(future.passed)
        self.assertIn("FUTURE_SOURCE", self.codes(future))

    def test_unknown_and_invalid_metadata_are_blocking(self):
        text = "numero_de_cliente,mcomisiones,ctrx_quarter\n1,1,2\n"
        for metadata, code in (([], "INVALID_METADATA"), ({"x": 1}, "UNKNOWN_METADATA_FIELD"),
                               ({"source_months": []}, "INVALID_SOURCE_METADATA"),
                               ({"source_months": {"unknown": 202001}}, "UNKNOWN_SOURCE"),
                               ({"source_months": {"actividad": 202013}}, "INVALID_SOURCE_MONTH"),
                               ({"complete_population": "yes"}, "INVALID_POPULATION_METADATA")):
            with self.subTest(code=code):
                self.assertIn(code, self.codes(self.run_validation(text, metadata=metadata)))

    def test_changed_file_during_validation_cannot_return_valid_result(self):
        self.path.write_text("numero_de_cliente,mcomisiones,ctrx_quarter\n1,1,2\n", encoding="utf-8")
        def mutate(path):
            with path.open("ab") as output:
                output.write(b"2,1,2\n")
            return "hash"
        with patch("churn_pipeline.validation.validator.sha256_file", side_effect=mutate):
            with self.assertRaises(SourceChanged):
                validate_csv(self.path, 202001, self.schema)
