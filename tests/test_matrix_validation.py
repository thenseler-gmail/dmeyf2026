from contextlib import contextmanager, redirect_stderr, redirect_stdout
import io
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from churn_pipeline.cli import main
from churn_pipeline.features import FeaturePlan, FeatureReader, MatrixValidationError, MatrixValidator
from churn_pipeline.features.validation import client_digest
from feature_fixtures import create_feature_database


class MatrixTests(unittest.TestCase):
    def validate(self, rows, *, clients=(1, 2), columns=('numero_de_cliente', 'm', 'lag'), missing_history=()):
        validator = MatrixValidator(columns, ('m', 'lag'), len(clients),
                                    client_digest((client,) for client in clients),
                                    missing_history=missing_history)
        for row in rows:
            validator.add(row)
        report = validator.finish()
        json.dumps(report, allow_nan=False)
        return report

    def errors(self, report):
        return {issue['code'] for issue in report['issues'] if issue['severity'] == 'ERROR'}

    def test_valid_profiles_preserve_zero_and_missing_separately(self):
        result = self.validate([(1, 0., None), (2, 2., 3.)])
        self.assertTrue(result['passed'])
        self.assertEqual(result['profiles']['m']['zero'], 1)
        self.assertEqual(result['profiles']['lag']['missing_fraction'], .5)
        self.assertEqual(result['profiles']['m']['maximum'], 2.)
        self.assertEqual(result['model_contract_status'], 'PENDING')

    def test_nulls_and_constant_columns_warn_without_imputation(self):
        result = self.validate([(1, 0., None), (2, 0., None)])
        self.assertTrue(result['passed'])
        self.assertEqual(result['status'], 'VALID_WITH_WARNINGS')
        self.assertEqual({issue['code'] for issue in result['issues']}, {'CONSTANT_COLUMN', 'ALL_MISSING_COLUMN'})
        self.assertIsNone(result['profiles']['lag']['minimum'])

    def test_invalid_numeric_values_are_blocking_and_json_stays_finite(self):
        for value in (math.nan, math.inf, -math.inf, 1e39, '1', True):
            with self.subTest(value=value):
                report = self.validate([(1, value, None), (2, 1., 2.)])
                self.assertFalse(report['passed'])

    def test_same_row_count_with_wrong_client_is_rejected(self):
        result = self.validate([(1, 1., 2.), (3, 2., 3.)])
        self.assertEqual(self.errors(result), {'CLIENT_COVERAGE'})

    def test_duplicate_unordered_and_invalid_ids_are_rejected(self):
        for clients in ((1, 1), (2, 1), (1., 2), (None, 2), (-1, 2), (True, 2)):
            with self.subTest(clients=clients):
                result = self.validate([(client, 1., 2.) for client in clients])
                self.assertFalse(result['passed'])

    def test_wrong_order_or_extra_target_column_is_rejected(self):
        for columns in (('numero_de_cliente', 'lag', 'm'), ('numero_de_cliente', 'm', 'lag', 'target')):
            with self.subTest(columns=columns):
                self.assertIn('COLUMN_CONTRACT', self.errors(self.validate([(1, 1., 2.), (2, 2., 3.)], columns=columns)))

    def test_width_and_empty_matrix_are_rejected(self):
        self.assertIn('ROW_WIDTH', self.errors(self.validate([(1, 1.), (2, 2., 3.)])))
        self.assertIn('ROW_COVERAGE', self.errors(self.validate([])))

    def test_incomplete_history_is_diagnostic_and_not_eligible(self):
        result = self.validate([(1, 1., None), (2, 2., None)], missing_history=(201912,))
        self.assertTrue(result['passed'])
        self.assertFalse(result['eligible_for_model_validation'])
        self.assertFalse(result['history_complete'])


class MatrixExportTests(unittest.TestCase):
    def test_invalid_matrix_does_not_replace_previous_export(self):
        class BrokenReader(FeatureReader):
            @contextmanager
            def rows(self, *args, **kwargs):
                with super().rows(*args, **kwargs) as (cursor, summary):
                    yield ((client + 10, *values) for client, *values in cursor), summary

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            plan = FeaturePlan(('m',), ('m',), ('m',), {})
            db = root / 'test.sqlite3'
            create_feature_database(db, plan, [{'foto_mes': 202001, 'numero_de_cliente': 1, 'm': 2}])
            output = root / 'features.csv'
            output.write_text('previous', encoding='utf-8')
            with self.assertRaises(MatrixValidationError) as rejected:
                BrokenReader(db).calculate(202001, plan, output=output)
            self.assertEqual(output.read_text(), 'previous')
            self.assertFalse(rejected.exception.report['validation']['passed'])
            self.assertEqual(list(root.glob('.*.tmp')), [])

    def test_cli_persists_invalid_report_and_returns_eight(self):
        report = {'validation': {'passed': False, 'status': 'INVALID'}, 'output': None}
        out, err = io.StringIO(), io.StringIO()
        with tempfile.TemporaryDirectory() as directory:
            plan = FeaturePlan(('m',), ('m',), ('m',), {})
            with patch('churn_pipeline.cli.load_plan', return_value=plan), \
                 patch('churn_pipeline.cli.FeatureReader.calculate', side_effect=MatrixValidationError(report)), \
                 redirect_stdout(out), redirect_stderr(err):
                result = main(['features', '202001', '--root', directory])
            saved = json.loads((Path(directory) / 'reports/features' / f'202001_{plan.sha256}.json').read_text())
            self.assertFalse(saved['validation']['passed'])
            self.assertEqual(result, 8)
            self.assertEqual(json.loads(err.getvalue())['status'], 'INVALID_FEATURES')
            self.assertEqual(out.getvalue(), '')
