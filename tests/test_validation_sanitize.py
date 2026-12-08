"""Etapa 25: la copia saneada del CSV del mes y su validación."""

import csv
from pathlib import Path
import tempfile
import unittest

from churn_pipeline.validation import Schema, validate_csv
from churn_pipeline.validation.sanitize import CannotSanitize, sanitize_csv, sanitize_issues

HEADER = "numero_de_cliente,foto_mes,mcomisiones,ctrx_quarter\n"


class SanitizeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / "202001.csv"
        self.copy = self.root / "saneado.csv"
        self.schema = Schema(("mcomisiones", "ctrx_quarter"))

    def sanitize(self, text, *, encoding="utf-8"):
        self.path.write_bytes(text.encode(encoding))
        before = self.path.read_bytes()
        original = validate_csv(self.path, 202001, self.schema)
        summary = sanitize_csv(self.path, self.copy, 202001, self.schema)
        self.assertEqual(self.path.read_bytes(), before)   # el original no se toca
        report = validate_csv(self.copy, 202001, self.schema, allow_empty_rows=True)
        self.assertTrue(report.passed, [i for i in report.issues if i.severity == "ERROR"])
        with self.copy.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.reader(handle))
        return original, summary, report, rows

    @staticmethod
    def codes(report):
        return {i.code for i in report.issues if i.severity == "ERROR"}

    def test_out_of_range_value_is_rejected_strictly_and_blanked_in_the_copy(self):
        original, summary, _, rows = self.sanitize(HEADER + "1,202001,1e39,2\n2,202001,3,4\n")
        self.assertIn("VALUE_OUT_OF_RANGE", self.codes(original))
        self.assertEqual(rows[1], ["1", "202001", "", "2"])
        self.assertEqual(summary["values_blanked"], {"mcomisiones": 1})

    def test_real_sized_values_stay_valid(self):
        self.path.write_text(HEADER + "1,202001,535820112.72,-1e15\n", encoding="utf-8")
        self.assertTrue(validate_csv(self.path, 202001, self.schema).passed)

    def test_invalid_numeric_becomes_empty(self):
        original, summary, _, rows = self.sanitize(HEADER + "1,202001,abc,2\n2,202001,inf,4\n")
        self.assertIn("INVALID_NUMERIC", self.codes(original))
        self.assertEqual([r[2] for r in rows[1:]], ["", ""])
        self.assertEqual(summary["values_blanked"], {"mcomisiones": 2})

    def test_missing_numeric_column_is_completed_empty(self):
        original, summary, _, rows = self.sanitize("numero_de_cliente,foto_mes,ctrx_quarter\n1,202001,2\n")
        self.assertIn("MISSING_COLUMN", self.codes(original))
        self.assertEqual(rows[0], ["numero_de_cliente", "foto_mes", "mcomisiones", "ctrx_quarter"])
        self.assertEqual(rows[1], ["1", "202001", "", "2"])
        self.assertEqual(summary["absent_columns"], ["mcomisiones"])
        self.assertIn("INPUT_COLUMN_COMPLETED", {i.code for i in sanitize_issues(summary)})

    def test_missing_client_column_cannot_be_sanitized(self):
        self.path.write_text("foto_mes,mcomisiones,ctrx_quarter\n202001,1,2\n", encoding="utf-8")
        with self.assertRaises(CannotSanitize) as raised:
            sanitize_csv(self.path, self.copy, 202001, self.schema)
        self.assertEqual(raised.exception.code, "MISSING_CLIENT_COLUMN")
        self.assertFalse(self.copy.exists())

    def test_empty_file_and_header_only_cannot_be_sanitized(self):
        for text in ("", HEADER):
            with self.subTest(text=text):
                self.path.write_text(text, encoding="utf-8")
                with self.assertRaises(CannotSanitize):
                    sanitize_csv(self.path, self.copy, 202001, self.schema)

    def test_header_spaces_case_duplicates_target_and_unknown_columns(self):
        text = (" numero_de_cliente ,FOTO_MES,mcomisiones,mcomisiones,clase_ternaria,,otra,ctrx_quarter\n"
                "1,202001,5,9,BAJA+2,x,y,2\n")
        original, summary, _, rows = self.sanitize(text)
        self.assertTrue({"INVALID_HEADER", "DUPLICATE_HEADER", "TARGET_IN_INPUT"} <= self.codes(original))
        self.assertEqual(rows[1], ["1", "202001", "5", "2"])   # queda la primera mcomisiones
        reasons = sorted(d["reason"] for d in summary["columns_dropped"])
        self.assertEqual(reasons, ["clase", "fuera_del_contrato", "repetida", "sin_nombre"])
        self.assertEqual(summary["header_renamed"], 2)

    def test_bad_rows_are_dropped(self):
        text = HEADER + "1,202001,1,2\n2,202001,1\nx,202001,1,2\n3,201912,1,2\n4,202001,1,2\n"
        original, summary, report, rows = self.sanitize(text)
        self.assertTrue({"WRONG_FIELD_COUNT", "INVALID_CLIENT_ID", "WRONG_MONTH"} <= self.codes(original))
        # Etapa 30: la fila cortada del cliente 2 se lee (cliente y mes): queda vacía.
        self.assertEqual([r[0] for r in rows[1:]], ["1", "2", "4"])
        self.assertEqual(rows[2], ["2", "202001", "", ""])
        self.assertEqual(summary["rows_dropped"], dict(cantidad_de_campos=0, cliente_invalido=1, otro_mes=1))
        self.assertEqual(summary["rows_kept_empty"], 1)
        self.assertEqual(report.rows, 3)

    def test_rows_with_other_field_count_keep_the_client_only_if_client_and_month_are_readable(self):
        # Etapa 30: un cliente que desaparece parece una baja. Cortada, con campos de más, sin mes
        # legible o con otro mes: solo las dos primeras se conservan.
        text = (HEADER + "1,202001,1\n2,202001,1,2,9\n3,2020,1\n4\n5,201912,1\nz,202001,1\n"
                "6,202001,1,2\n")
        original, summary, report, rows = self.sanitize(text)
        self.assertEqual(sorted(rows[1:]), [["1", "202001", "", ""], ["2", "202001", "", ""],
                                            ["6", "202001", "1", "2"]])
        self.assertEqual(summary["rows_kept_empty"], 2)
        self.assertEqual(summary["rows_dropped"]["cantidad_de_campos"], 4)
        self.assertIn(("INPUT_ROWS_KEPT_EMPTY", 2), {(i.code, i.count) for i in sanitize_issues(summary)})

    def test_a_cut_row_does_not_replace_the_complete_row_of_the_same_client(self):
        for text in (HEADER + "1,202001,1\n1,202001,5,6\n", HEADER + "1,202001,5,6\n1,202001,1\n"):
            _, summary, _, rows = self.sanitize(text)
            self.assertEqual(rows[1:], [["1", "202001", "5", "6"]])
            self.assertEqual(summary["duplicates_dropped"], 1)

    def test_without_month_column_the_client_alone_is_enough(self):
        header = "numero_de_cliente,mcomisiones,ctrx_quarter\n"
        _, summary, _, rows = self.sanitize(header + "1,3\n2,3,4\n")
        self.assertEqual(sorted(rows[1:]), [["1", "202001", "", ""], ["2", "202001", "3", "4"]])
        self.assertEqual(summary["rows_kept_empty"], 1)

    def test_unreadable_month_takes_the_month_of_the_file_name(self):
        _, summary, _, rows = self.sanitize(HEADER + "1,,1,2\n2,202001,1,2\n")
        self.assertEqual(rows[1][1], "202001")
        self.assertEqual(summary["month_from_filename"], 1)

    def test_file_of_another_month_cannot_be_sanitized(self):
        self.path.write_text(HEADER + "1,201912,1,2\n2,201912,1,2\n3,202001,1,2\n", encoding="utf-8")
        with self.assertRaises(CannotSanitize) as raised:
            sanitize_csv(self.path, self.copy, 202001, self.schema)
        self.assertEqual(raised.exception.code, "OTHER_MONTH_FILE")

    def test_duplicates_keep_the_row_with_more_values_then_the_first(self):
        text = HEADER + "1,202001,,\n2,202001,7,8\n1,202001,5,6\n2,202001,9,9\n3,202001,1,1\n3,202001,1,1\n"
        original, summary, _, rows = self.sanitize(text)
        self.assertTrue({"EXACT_DUPLICATE_CLIENT", "CONFLICTING_DUPLICATE_CLIENT"} <= self.codes(original))
        self.assertEqual(sorted(rows[1:]), [["1", "202001", "5", "6"], ["2", "202001", "7", "8"],
                                            ["3", "202001", "1", "1"]])
        self.assertEqual(summary["duplicates_dropped"], 3)

    def test_rows_without_any_value_are_kept_with_a_warning(self):
        original, summary, report, rows = self.sanitize(HEADER + "1,202001,,\n2,202001,1,2\n")
        self.assertIn("NO_OBSERVED_FEATURES", self.codes(original))
        self.assertEqual(len(rows), 3)
        self.assertEqual(summary["empty_rows_kept"], 1)
        self.assertIn(("NO_OBSERVED_FEATURES", "WARNING"), {(i.code, i.severity) for i in report.issues})

    def test_latin1_semicolon_and_decimal_comma(self):
        text = "numero_de_cliente;foto_mes;mcomisiones;ctrx_quarter;comentario\n1;202001;12,5;2;año\n"
        original, summary, _, rows = self.sanitize(text, encoding="latin-1")
        self.assertIn("MALFORMED_CSV", self.codes(original))
        self.assertEqual((summary["encoding"], summary["delimiter"]), ("latin-1", ";"))
        self.assertEqual(rows[1], ["1", "202001", "12.5", "2"])
        self.assertEqual(summary["decimal_comma_fixed"], 1)

    def test_semicolon_file_with_decimal_comma_in_client_and_month(self):
        text = "numero_de_cliente;foto_mes;mcomisiones;ctrx_quarter\n7,0;202001,0;1,5;2\n"
        _, summary, _, rows = self.sanitize(text)
        self.assertEqual(rows[1], ["7", "202001", "1.5", "2"])
        self.assertEqual(summary["rows_dropped"]["cliente_invalido"], 0)

    def test_semicolon_file_with_decimal_comma_and_exponent(self):
        # 201910 trae un número de cliente escrito como 4.8e+07; con `;` llega como 4,8e+07.
        text = "numero_de_cliente;foto_mes;mcomisiones;ctrx_quarter\n4,8e+07;202001;1,5e-05;2\n"
        _, summary, _, rows = self.sanitize(text)
        self.assertEqual(rows[1][:2], ["48000000", "202001"])
        self.assertEqual(float(rows[1][2]), 1.5e-05)
        self.assertEqual(summary["rows_dropped"]["cliente_invalido"], 0)
        self.assertEqual(summary["values_blanked"], {})

    def test_stray_quote_is_read_leniently(self):
        original, _, _, rows = self.sanitize(HEADER + '1,202001,"1"0,2\n2,202001,3,4\n')
        self.assertIn("MALFORMED_CSV", self.codes(original))
        self.assertEqual(rows[2], ["2", "202001", "3", "4"])

    def test_no_row_left_cannot_be_sanitized(self):
        self.path.write_text(HEADER + "x,202001,1,2\n", encoding="utf-8")
        with self.assertRaises(CannotSanitize) as raised:
            sanitize_csv(self.path, self.copy, 202001, self.schema)
        self.assertEqual(raised.exception.code, "NO_ROWS_LEFT")

    def test_issues_are_warnings_without_client_data(self):
        _, summary, _, _ = self.sanitize(HEADER + "1,202001,abc,2\n1,202001,1,2\n")
        issues = sanitize_issues(summary)
        self.assertTrue(all(i.severity == "WARNING" for i in issues))
        self.assertNotIn("abc", repr(summary) + repr(issues))


if __name__ == "__main__":
    unittest.main()
