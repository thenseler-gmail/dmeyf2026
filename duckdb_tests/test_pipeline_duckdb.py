"""Real CLI composition 01-04 with DuckDB and synthetic Clara golden data."""

from contextlib import redirect_stderr, redirect_stdout
import csv
from dataclasses import replace
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import duckdb

from churn_pipeline.cli import main
from churn_pipeline.features import DuckDBFeatureReader, load_plan
from churn_pipeline.reception import DuckDBRegistry, FileLock
from churn_pipeline.validation import SchemaError
from churn_pipeline.ingestion.duckdb import read_duckdb_sql


class DuckDBPipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project = Path(__file__).resolve().parents[1]
        self.fixture = json.loads((self.project / 'tests/fixtures/features_b0_golden.json').read_text(encoding='utf-8'))
        self.schema = self.project / 'config/validation.json'
        self.plan = self.project / 'config/features_b0.json'
        self.path = self.root / 'state/churn.duckdb'
        self.assertEqual(self.command(['inicializar-bd'])[0], 0)
        (self.root / 'inbox').mkdir()

    def command(self, args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main([*args, '--root', str(self.root)])
        return code, json.loads(out.getvalue() or err.getvalue())

    def write_month(self, month, *, duplicate=False):
        rows = [dict(row) for row in self.fixture['input_rows'] if row['foto_mes'] == month]
        if duplicate:
            rows.append(rows[0])
        path = self.root / 'inbox' / f'{month}.csv'
        with path.open('w', newline='', encoding='utf-8') as source:
            writer = csv.DictWriter(source, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        return path

    def load_month(self, month):
        return self.command(['cargar', str(self.write_month(month)), '--schema', str(self.schema), '--engine', 'duckdb'])

    def features(self, *extra):
        return self.command(['features', '202001', '--plan', str(self.plan), '--engine', 'duckdb', *extra])

    def test_cli_bootstrap_scoring_matrix_and_replay_match_reference(self):
        for month in (201911, 201912, 202001):
            code, result = self.load_month(month)
            self.assertEqual(code, 0, result)
            self.assertEqual(result['ingestion']['status'], 'INGESTED')
        code, summary = self.features('--export-csv')
        self.assertEqual(code, 0, summary)
        self.assertEqual((summary['rows'], summary['feature_count'], summary['engine']), (3, 634, 'duckdb'))
        self.assertTrue(summary['validation']['passed'])
        self.assertTrue(summary['validation']['eligible_for_model_validation'])
        self.assertEqual(summary['validation']['model_contract_status'], 'PENDING')
        with Path(summary['output']).open(newline='', encoding='utf-8') as source:
            rows = list(csv.reader(source))
        self.assertEqual(rows[0], ['numero_de_cliente', *self.fixture['columns']])
        self.assertEqual([int(row[0]) for row in rows[1:]], self.fixture['ids'])
        self.assertEqual([[None if value == '' else float(value) for value in row[1:]] for row in rows[1:]], self.fixture['expected'])
        self.assertTrue(Path(summary['report_path']).is_file())
        code, replay = self.load_month(202001)
        self.assertEqual(code, 0, replay)
        self.assertEqual(replay['ingestion']['status'], 'ALREADY_INGESTED')
        with duckdb.connect(str(self.path), read_only=True) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM ops.ingestions').fetchone()[0], 3)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM ops.publications').fetchone()[0], 0)
            self.assertEqual(db.execute('SELECT DISTINCT status FROM ops.attempts').fetchall(), [('INGESTED',)])
            self.assertEqual(db.execute("SELECT COUNT(*) FROM ops.validation_runs WHERE node='02_VALIDACION_RAW'").fetchone()[0], 4)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM ops.validation_runs WHERE node='05_VALIDACION_FEATURES'").fetchone()[0], 1)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM marts.validation_runs_latest').fetchone()[0], 4)
        self.assertFalse((self.root / 'state/registry.sqlite3').exists())
        self.assertFalse(summary['campaign_generated'])

    def test_missing_history_blocks_and_partial_requires_explicit_option(self):
        self.assertEqual(self.load_month(202001)[0], 0)
        code, missing = self.features()
        self.assertEqual((code, missing['status']), (7, 'HISTORY_MISSING'))
        with duckdb.connect(str(self.path), read_only=True) as db:
            self.assertEqual(db.execute("SELECT code FROM marts.validation_issues_latest WHERE node='05_VALIDACION_FEATURES'").fetchall(), [('HISTORY_MISSING',)])
        code, partial = self.features('--allow-missing-history')
        self.assertEqual(code, 0, partial)
        self.assertEqual(partial['missing_history_months'], [201912, 201911])
        self.assertTrue(partial['partial_history_allowed'])
        self.assertFalse(partial['validation']['eligible_for_model_validation'])

    def test_wrong_clients_with_same_count_write_invalid_report_and_preserve_export(self):
        for month in (201911, 201912, 202001):
            self.assertEqual(self.load_month(month)[0], 0)
        code, original = self.features('--export-csv')
        self.assertEqual(code, 0, original)
        export = Path(original['output'])
        contents = export.read_bytes()

        def broken_query(name):
            sql = read_duckdb_sql(name)
            if name == 'features_b0_call.sql':
                sql = sql.replace('SELECT *', 'SELECT * REPLACE (numero_de_cliente + 99 AS numero_de_cliente)')
            return sql

        with patch('churn_pipeline.features.duckdb.read_duckdb_sql', side_effect=broken_query):
            code, result = self.features('--export-csv')
        self.assertEqual((code, result['status']), (8, 'INVALID_FEATURES'))
        saved = json.loads(Path(original['report_path']).read_text(encoding='utf-8'))
        self.assertFalse(saved['validation']['passed'])
        self.assertIn('CLIENT_COVERAGE', {issue['code'] for issue in saved['validation']['issues']})
        self.assertIsNone(saved['output'])
        self.assertEqual(export.read_bytes(), contents)
        self.assertEqual(list(export.parent.glob('.*.tmp')), [])

    def test_invalid_data_then_correction_preserves_originals_and_first_arrival(self):
        path = self.write_month(202001, duplicate=True)
        arguments = ['cargar', str(path), '--schema', str(self.schema), '--engine', 'duckdb']
        code, rejected = self.command(arguments)
        self.assertEqual((code, rejected['status']), (6, 'INVALID'))
        registry = DuckDBRegistry(self.path)
        previous = registry.latest_attempt(202001)
        self.write_month(202001)
        code, result = self.command(arguments)
        self.assertEqual(code, 0, result)
        current = registry.latest_attempt(202001)
        self.assertEqual(current['first_arrival_at'], previous['first_arrival_at'])
        self.assertEqual(current['previous_attempt_id'], previous['attempt_id'])
        self.assertNotEqual(current['original_path'], previous['original_path'])
        self.assertTrue(Path(previous['original_path']).is_file())
        with duckdb.connect(str(self.path), read_only=True) as db:
            self.assertEqual(db.execute("SELECT status FROM ops.validation_runs WHERE node='02_VALIDACION_RAW' ORDER BY run_order").fetchall(),
                             [('INVALID',), ('VALID_WITH_WARNINGS',)])
            self.assertEqual(db.execute("SELECT COUNT(*) FROM marts.validation_issues_latest WHERE code='DUPLICATE_CLIENT'").fetchone()[0], 0)

    def test_mixed_engine_root_is_rejected(self):
        code, result = self.command(['cargar', str(self.write_month(202001)), '--schema', str(self.schema)])
        self.assertEqual((code, result['status']), (1, 'FAILED'))
        self.assertFalse((self.root / 'state/registry.sqlite3').exists())

    def test_catalog_reinstall_is_noop_and_lock_blocks_new_attempt(self):
        code, result = self.command(['inicializar-bd'])
        self.assertEqual((code, result['applied']), (0, []))
        with FileLock(self.root / 'state/operation.lock').hold():
            code, busy = self.load_month(202001)
        self.assertEqual((code, busy['status']), (3, 'BUSY'))
        self.assertIsNone(DuckDBRegistry(self.path).latest_attempt(202001))

    def test_uninstalled_recipe_is_not_silently_replaced_by_b0(self):
        plan = replace(load_plan(self.plan), version='uninstalled-v2')
        with self.assertRaises(SchemaError):
            DuckDBFeatureReader(self.path).calculate(202001, plan)
