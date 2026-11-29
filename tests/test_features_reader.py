from contextlib import closing
import csv
from pathlib import Path
import sqlite3
import tempfile
import unittest

from churn_pipeline.features import FeaturePlan, FeatureReader, HistoryMissing
from feature_fixtures import create_feature_database


class ReaderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / "data.sqlite3"
        self.plan = FeaturePlan(("m",), ("m",), ("m", "m__lag1", "m__delta1", "m__lag2"), {})

    def rows(self, month=202001, plan=None, **kwargs):
        with FeatureReader(self.path).rows(month, plan or self.plan, **kwargs) as (cursor, summary):
            return list(cursor), summary

    def test_calendar_missing_client_and_stable_client_order(self):
        create_feature_database(self.path, self.plan, [
            {"foto_mes": 201911, "numero_de_cliente": 1, "m": 100},
            {"foto_mes": 201912, "numero_de_cliente": 1, "m": 110},
            {"foto_mes": 202001, "numero_de_cliente": 2, "m": 50},
            {"foto_mes": 202001, "numero_de_cliente": 1, "m": 125}])
        rows, _ = self.rows()
        self.assertEqual(rows, [(1, 125., 110., 15., 100.), (2, 50., None, None, None)])

    def test_missing_month_is_not_replaced_by_previous_available_row(self):
        create_feature_database(self.path, self.plan, [
            {"foto_mes": 201910, "numero_de_cliente": 1, "m": 1},
            {"foto_mes": 201912, "numero_de_cliente": 1, "m": 10},
            {"foto_mes": 202001, "numero_de_cliente": 1, "m": 20}])
        with self.assertRaises(HistoryMissing):
            self.rows()
        rows, summary = self.rows(allow_missing_history=True)
        self.assertEqual(rows[0][-1], None)
        self.assertEqual(summary["missing_history_months"], [201911])

    def test_future_month_cannot_change_features(self):
        create_feature_database(self.path, self.plan, [
            {"foto_mes": month, "numero_de_cliente": 1, "m": value}
            for month, value in ((201911, 1), (201912, 2), (202001, 3))])
        before = self.rows()[0]
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO ingestions VALUES(202002,1,'future','future')")
            db.execute("INSERT INTO clientes_mes VALUES(202002,1,9999999)")
        self.assertEqual(self.rows()[0], before)

    def test_known_mask_applies_to_features_without_modifying_raw_data(self):
        create_feature_database(self.path, self.plan, [
            {"foto_mes": month, "numero_de_cliente": 1, "m": value}
            for month, value in ((201911, 1), (201912, 2), (202001, 3))])
        masked = FeaturePlan(self.plan.raw_columns, self.plan.history_sources, self.plan.columns, {"201912": ["m"]})
        self.assertEqual(self.rows(plan=masked)[0], [(1, 3., None, None, 1.)])
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT m FROM clientes_mes WHERE foto_mes=201912").fetchone()[0], 2)

    def test_raw_rounding_happens_before_delta(self):
        create_feature_database(self.path, self.plan, [
            {"foto_mes": month, "numero_de_cliente": 1, "m": value}
            for month, value in ((201911, 1), (201912, 1_000_000_000), (202001, 1_000_000_001))])
        self.assertEqual(self.rows()[0][0][3], 0.)

    def test_range_requires_all_six_calendar_observations(self):
        plan = FeaturePlan(("m",), ("m",), ("m__f1_range_W6",), {})
        create_feature_database(self.path, plan, [
            {"foto_mes": month, "numero_de_cliente": 1, "m": value}
            for value, month in enumerate((201908, 201909, 201910, 201911, 201912, 202001))])
        self.assertEqual(self.rows(plan=plan)[0], [(1, 5.)])
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE clientes_mes SET m=NULL WHERE foto_mes=201910")
        self.assertEqual(self.rows(plan=plan)[0], [(1, None)])

    def test_overflow_does_not_replace_previous_export(self):
        plan = FeaturePlan(("m",), ("m",), ("m",), {})
        create_feature_database(self.path, plan, [{"foto_mes": 202001, "numero_de_cliente": 1, "m": 1e39}])
        output = self.root / "features.csv"
        output.write_text("previous", encoding="utf-8")
        with self.assertRaises(sqlite3.OperationalError):
            FeatureReader(self.path).calculate(202001, plan, output=output)
        self.assertEqual(output.read_text(), "previous")

    def test_export_contains_ordered_contract_and_empty_missing_cells(self):
        create_feature_database(self.path, self.plan, [
            {"foto_mes": month, "numero_de_cliente": 1, "m": value}
            for month, value in ((201911, 1), (201912, None), (202001, 3))])
        output = self.root / "features.csv"
        summary = FeatureReader(self.path).calculate(202001, self.plan, output=output)
        with output.open(newline="") as source:
            rows = list(csv.reader(source))
        self.assertEqual(rows[0], ["numero_de_cliente", *self.plan.columns])
        self.assertEqual(rows[1], ["1", "3.0", "", "", "1.0"])
        self.assertEqual(summary["missing_values"], 2)
