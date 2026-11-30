from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

import duckdb

from churn_pipeline.database import install_catalog
from churn_pipeline.quality import QualityStore, MATRIX_NODE, SCORE_NODE
from churn_pipeline.features import HistoryMissing


class QualityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'churn.duckdb'
        install_catalog(self.path, code_revision='test')
        self.store = QualityStore(self.path, code_version='test')

    def query(self, sql):
        with duckdb.connect(str(self.path), read_only=True) as db:
            return db.execute(sql).fetchall()

    def report(self, *, issues=None, status='VALID_WITH_WARNINGS'):
        return {'month': 202001, 'plan_sha256': 'plan',
                'validation': {'status': status, 'passed': status != 'INVALID',
                               'issues': issues if issues is not None else [
                                   {'code': 'ALL_MISSING_COLUMN', 'severity': 'WARNING', 'column': 'm', 'count': 1}]}}

    def test_scoring_events_are_separate_and_visible_without_new_migration(self):
        self.store.record_matrix(self.report(), 'matrix.json', run_id='matrix')
        self.store.record(month=202001, node=SCORE_NODE, contract_sha256='release-contract',
                          report=self.report(), report_path='scores.json', run_id='score')
        self.assertEqual(self.query('SELECT node,count(*) FROM marts.validation_runs_latest GROUP BY node ORDER BY node'),
                         [(MATRIX_NODE, 1), (SCORE_NODE, 1)])
        self.assertEqual(self.query("SELECT count(*) FROM marts.validation_issues_latest WHERE node='06_SCORING'"), [(1,)])

    def test_report_and_normalized_issues_survive_reopening(self):
        report = self.report()
        self.store.record_matrix(report, 'features.json', run_id='one')
        row = self.query('SELECT month,node,status,report_json FROM ops.validation_runs')[0]
        self.assertEqual(row[:3], (202001, MATRIX_NODE, 'VALID_WITH_WARNINGS'))
        self.assertEqual(json.loads(row[3]), report)
        self.assertEqual(self.query('SELECT severity,column_name,occurrence_count FROM ops.validation_issues'), [('WARNING', 'm', 1)])

    def test_same_event_is_idempotent_changed_event_is_rejected(self):
        report = self.report()
        self.store.record_matrix(report, 'features.json', run_id='one')
        self.store.record_matrix(deepcopy(report), 'features.json', run_id='one')
        changed = self.report(status='INVALID')
        with self.assertRaises(ValueError):
            self.store.record_matrix(changed, 'features.json', run_id='one')
        self.assertEqual(self.query('SELECT COUNT(*) FROM ops.validation_runs'), [(1,)])
        self.assertEqual(self.query('SELECT COUNT(*) FROM ops.validation_issues'), [(1,)])

    def test_latest_view_does_not_count_warnings_from_older_retry(self):
        self.store.record_matrix(self.report(), 'same.json', run_id='one')
        self.store.record_matrix(self.report(issues=[], status='VALID'), 'same.json', run_id='two')
        self.assertEqual(self.query('SELECT COUNT(*) FROM ops.validation_runs'), [(2,)])
        self.assertEqual(self.query('SELECT run_id,status FROM marts.validation_runs_latest'), [('two', 'VALID')])
        self.assertEqual(self.query('SELECT COUNT(*) FROM marts.validation_issues_latest'), [(0,)])
        self.assertIn('ALL_MISSING_COLUMN', self.query("SELECT report_json FROM ops.validation_runs WHERE run_id='one'")[0][0])

    def test_failed_issue_insert_rolls_back_run_and_all_issues(self):
        report = self.report(issues=[{'code': 'A', 'severity': 'WARNING', 'count': 1},
                                    {'code': 'B', 'severity': 'UNKNOWN', 'count': 1}])
        with self.assertRaises(duckdb.ConstraintException):
            self.store.record_matrix(report, 'features.json', run_id='broken')
        self.assertEqual(self.query('SELECT COUNT(*) FROM ops.validation_runs'), [(0,)])
        self.assertEqual(self.query('SELECT COUNT(*) FROM ops.validation_issues'), [(0,)])

    def test_contracts_remain_separate_in_latest_view(self):
        first = self.report()
        second = self.report(issues=[], status='VALID')
        second['plan_sha256'] = 'different'
        self.store.record_matrix(first, None, run_id='one')
        self.store.record_matrix(second, None, run_id='two')
        self.assertEqual(self.query('SELECT COUNT(*) FROM marts.validation_runs_latest'), [(2,)])

    def test_technical_failure_has_stable_code_without_exception_details(self):
        self.store.record_failure(202001, 'plan', HistoryMissing('sensitive details'), run_id='failed')
        self.assertEqual(self.query('SELECT status FROM ops.validation_runs'), [('ERROR',)])
        self.assertEqual(self.query('SELECT code,severity FROM ops.validation_issues'), [('HISTORY_MISSING', 'ERROR')])
        self.assertNotIn('sensitive details', self.query('SELECT report_json FROM ops.validation_runs')[0][0])
