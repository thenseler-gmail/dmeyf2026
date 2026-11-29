import math
import unittest

from churn_pipeline.features import FeaturePlan, previous_month
from churn_pipeline.features.sql import float32
from churn_pipeline.validation import SchemaError


class PlanTests(unittest.TestCase):
    def test_calendar_crosses_year_and_zero_lag(self):
        self.assertEqual(previous_month(202001), 201912)
        self.assertEqual(previous_month(202001, 2), 201911)
        self.assertEqual(previous_month(202001, 0), 202001)

    def test_unknown_features_and_sources_are_rejected(self):
        for columns in (("m__avg4",), ("unknown__lag1",), ("m", "m")):
            with self.subTest(columns=columns), self.assertRaises(SchemaError):
                FeaturePlan(("m",), ("m",), columns, {})

    def test_plan_identity_tracks_precision_order_and_masks(self):
        first = FeaturePlan(("m",), ("m",), ("m", "m__lag1"), {})
        changed = FeaturePlan(("m",), ("m",), ("m__lag1", "m"), {})
        masked = FeaturePlan(("m",), ("m",), first.columns, {"201912": ["m"]})
        self.assertNotEqual(first.sha256, changed.sha256)
        self.assertNotEqual(first.sha256, masked.sha256)
        with self.assertRaises(SchemaError):
            FeaturePlan(("m",), ("m",), ("m",), {"202001": ["m"]})

    def test_float32_rounding_and_overflow(self):
        self.assertEqual(float32(1_000_000_001), float32(1_000_000_000))
        self.assertIsNone(float32(None))
        for value in (1e39, math.inf, math.nan):
            with self.subTest(value=value), self.assertRaises(ValueError):
                float32(value)
