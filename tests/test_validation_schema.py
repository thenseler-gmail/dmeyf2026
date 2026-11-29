import json
import math
from pathlib import Path
import tempfile
import unittest

from churn_pipeline.validation.schema import Schema, SchemaError, load_schema


class SchemaTests(unittest.TestCase):
    def test_contract_hash_tracks_rules_and_column_order(self):
        self.assertNotEqual(Schema(("a", "b")).sha256, Schema(("b", "a")).sha256)
        self.assertNotEqual(Schema(("a",)).sha256, Schema(("a",), mass_fraction=.9).sha256)

    def test_invalid_contract_is_rejected(self):
        for columns in ((), ("a", "a"), ("target",), ("Clase_ternaria",), ("foto_mes",), (" a",)):
            with self.subTest(columns=columns), self.assertRaises(SchemaError):
                Schema(columns)
        for threshold in (-1, 2, math.nan, True):
            with self.subTest(threshold=threshold), self.assertRaises(SchemaError):
                Schema(("a",), mass_fraction=threshold)

    def test_loader_rejects_typos_and_wrong_types(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "schema.json"
            path.write_text(json.dumps({"numeric_columns": ["a"]}), encoding="utf-8")
            self.assertEqual(load_schema(path).numeric_columns, ("a",))
            for data in ({"numeric_columns": "a"}, {"numeric_columns": ["a"], "typo": 1},
                         {"numeric_columns": ["a"], "missing_tokens": "NaN"}, []):
                with self.subTest(data=data), self.assertRaises(SchemaError):
                    path.write_text(json.dumps(data), encoding="utf-8")
                    load_schema(path)
