import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from churn_pipeline.features import FeatureReader, load_plan
from feature_fixtures import create_feature_database


class GoldenParityTests(unittest.TestCase):
    def test_all_634_features_match_frozen_clara_reference_exactly(self):
        root = Path(__file__).resolve().parents[1]
        fixture = json.loads((root / "tests/fixtures/features_b0_golden.json").read_text(encoding="utf-8"))
        self.assertTrue(fixture["synthetic"])
        reference = root / "referencias/clara_v1/repositorio/codigo/preparacion_catalogo.py"
        provenance = json.loads((root / "referencias/clara_v1/PROCEDENCIA.json").read_text(encoding="utf-8"))
        self.assertEqual(fixture["reference_sha256"], provenance["files"]["repositorio/codigo/preparacion_catalogo.py"])
        self.assertEqual(hashlib.sha256(reference.read_bytes()).hexdigest(), fixture["reference_sha256"])
        plan = load_plan(root / "config/features_b0.json")
        self.assertEqual(list(plan.columns), fixture["columns"])
        self.assertEqual(len(plan.columns), 634)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "features.sqlite3"
            create_feature_database(path, plan, fixture["input_rows"])
            with FeatureReader(path).rows(fixture["month"], plan) as (cursor, summary):
                rows = list(cursor)
            self.assertEqual([row[0] for row in rows], fixture["ids"])
            # Igualdad exacta, incluyendo nulos, sin tolerancia numérica.
            self.assertEqual([list(row[1:]) for row in rows], fixture["expected"])
