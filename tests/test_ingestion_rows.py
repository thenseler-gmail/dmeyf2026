from pathlib import Path
import tempfile
import unittest

from churn_pipeline.ingestion.rows import read_rows
from churn_pipeline.validation import Schema


class RowTests(unittest.TestCase):
    def test_numeric_types_missing_zero_and_month_from_context(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "original.csv"
            path.write_text("numero_de_cliente,m,c,extra\n1,0,2,x\n2,,3,y\n", encoding="utf-8")
            self.assertEqual(list(read_rows(path, 202001, Schema(("m", "c")))),
                             [(202001, 1, 0.0, 2.0), (202001, 2, None, 3.0)])

    def test_invalid_values_target_and_wrong_month_do_not_load(self):
        cases = ["numero_de_cliente,m\n1,inf\n", "numero_de_cliente,m\n1.5,1\n",
                 "numero_de_cliente,m,target\n1,1,0\n", "numero_de_cliente,m,foto_mes\n1,1,202002\n"]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "original.csv"
            for body in cases:
                with self.subTest(body=body), self.assertRaises(ValueError):
                    path.write_text(body, encoding="utf-8")
                    list(read_rows(path, 202001, Schema(("m",))))
