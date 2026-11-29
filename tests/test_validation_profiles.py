import math
import unittest

from churn_pipeline.validation.profiles import NumericProfile, check_reference, compare_reference, source
from churn_pipeline.validation.report import Issues, ValidationReport
from churn_pipeline.validation.schema import Schema, SchemaError


class ProfileTests(unittest.TestCase):
    def test_profile_is_finite_and_missing_is_not_zero(self):
        profile = NumericProfile()
        for value in ("", "0", "2", "-3", "inf", "bad"):
            profile.add(value, {""})
        result = profile.summary()
        self.assertEqual(result["observed"], 3)
        self.assertEqual(result["invalid_count"], 2)
        self.assertEqual(result["missing_fraction"], 1 / 6)
        self.assertEqual(result["zero_fraction"], 1 / 6)
        self.assertEqual((result["min"], result["max"]), (-3, 2))

    def test_distinct_tracking_is_bounded(self):
        profile = NumericProfile()
        for value in range(100):
            profile.add(str(value), set())
        self.assertEqual(profile.summary()["distinct_capped_at_5"], 5)
        self.assertEqual(len(profile.distinct), 5)

    def reference(self):
        schema = Schema(("m",))
        profile = NumericProfile()
        for value in range(1, 101):
            profile.add(str(value), set())
        return schema, {"month": 201912, "schema_sha256": schema.sha256,
                        "status": "VALID", "rows": 100, "profiles": {"m": profile.summary()}}

    def test_zero_shift_warns_without_claiming_source_defect(self):
        schema, previous = self.reference()
        profile = NumericProfile()
        for _ in range(100):
            profile.add("0", set())
        report = ValidationReport(202001, schema.version, schema.sha256, rows=100,
                                  profiles={"m": profile.summary()})
        issues = Issues()
        check_reference(previous, 202001, schema)
        compare_reference(report, previous, schema, issues)
        self.assertEqual([i.code for i in issues.result()], ["MASS_ZERO"])
        self.assertEqual(report.profiles["m"]["zero_fraction"], 1)

    def test_future_rejected_and_different_contract_not_used(self):
        schema, previous = self.reference()
        for changes in ({"month": 202001}, {"status": "INVALID"}, {"schema_sha256": "other"}, {"month": 201913}):
            with self.subTest(changes=changes), self.assertRaises(SchemaError):
                check_reference({**previous, **changes}, 202001, schema)

    def test_gap_does_not_compare_population_as_previous_calendar_month(self):
        schema, previous = self.reference()
        report = ValidationReport(202002, schema.version, schema.sha256, rows=10,
                                  profiles=previous["profiles"])
        issues = Issues()
        compare_reference(report, previous, schema, issues)
        self.assertEqual([i.code for i in issues.result()], ["REFERENCE_GAP"])

    def test_exact_ten_percent_population_drop_warns(self):
        schema, previous = self.reference()
        report = ValidationReport(202001, schema.version, schema.sha256, rows=90,
                                  profiles=previous["profiles"])
        issues = Issues()
        compare_reference(report, previous, schema, issues)
        self.assertIn("POPULATION_CHANGE", [i.code for i in issues.result()])

    def test_missing_and_nonzero_constant_warn_without_repair(self):
        schema, previous = self.reference()
        for text, expected in (("", "MASS_MISSING"), ("7", "NEW_CONSTANT")):
            with self.subTest(text=text):
                profile = NumericProfile()
                for _ in range(100):
                    profile.add(text, {""})
                report = ValidationReport(202001, schema.version, schema.sha256, rows=100,
                                          profiles={"m": profile.summary()})
                issues = Issues()
                compare_reference(report, previous, schema, issues)
                self.assertIn(expected, [i.code for i in issues.result()])

    def test_source_grouping_preserves_clara_rules(self):
        self.assertEqual(source("Visa_msaldototal"), "Visa")
        self.assertEqual(source("mcomisiones"), "rentabilidad_comisiones")
        self.assertEqual(source("ctrx_quarter"), "actividad")
