from pathlib import Path
import sqlite3
import tempfile
import unittest

from churn_pipeline.features import load_plan
from churn_pipeline.features.sql import build_query, float32, read_sql, render_query
from feature_fixtures import create_feature_database


class SQLAssetTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.plan = load_plan(self.root / "config/features_b0.json")

    def test_concrete_sql_matches_plan_and_versioned_templates(self):
        self.assertEqual(read_sql("features_b0.sql"), render_query(self.plan))
        sql, values = build_query(self.plan, 202001)
        self.assertEqual(sql, read_sql("features_b0.sql"))
        self.assertEqual(values, {"month": 202001})
        self.assertNotIn("$projections", sql)

    def test_sql_file_runs_directly_with_parameter_and_registered_function(self):
        # No FeatureReader ni compilador en el camino de ejecución de la consulta.
        rows = [{"foto_mes": month, "numero_de_cliente": 1,
                 **{column: float(index + 10) for column in self.plan.raw_columns}}
                for index, month in enumerate((201911, 201912, 202001))]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.sqlite3"
            create_feature_database(path, self.plan, rows)
            db = sqlite3.connect(path)
            try:
                db.create_function("churn_f32", 1, float32, deterministic=True)
                result = db.execute(read_sql("features_b0.sql"), {"month": 202001})
                names = [column[0] for column in result.description]
                values = result.fetchall()
            finally:
                db.close()
        self.assertEqual(names, ["numero_de_cliente", *self.plan.columns])
        self.assertEqual(len(values), 1)
        index = names.index("ctrx_quarter__delta1")
        self.assertEqual(values[0][index], 1.0)
