import tempfile,unittest
from pathlib import Path
from churn_pipeline.database import install_catalog
from churn_pipeline.dashboard_interactive import load_data
from churn_pipeline.quality import QualityStore


class DashboardDataTests(unittest.TestCase):
    def test_latest_reports_deduplicate_nodes_keep_columns_and_count_alerts_not_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/'test.duckdb';install_catalog(db,code_revision='test')
            quality=QualityStore(db,code_version='test')
            def record(node,report,run):
                quality.record(month=202001,node=node,contract_sha256='a',report=report,run_id=run)
            old=dict(status='VALID_WITH_WARNINGS',strategy='main',issues=[dict(code='CONSTANT_COLUMN',severity='WARNING',column='old',count=9)])
            record('05_VALIDACION_FEATURES',old,'retry-old')
            latest=dict(status='VALID_WITH_WARNINGS',strategy='main',issues=[dict(code='ALL_MISSING_ROWS',severity='WARNING',column='saldo',count=100)])
            record('05_VALIDACION_FEATURES',latest,'matrix')
            record('06_SCORING',latest,'scoring')
            record('02_VALIDACION_RAW',dict(status='VALID_WITH_WARNINGS',issues=[dict(code='NO_REFERENCE',severity='WARNING',count=1)]),'common')
            data=load_data(db,202001,'main');issues=data['issues']
            self.assertEqual(len(issues),2)
            issue=next(x for x in issues if x['strategy']=='main')
            self.assertEqual(issue['column'],'saldo');self.assertEqual(issue['count'],100)
            self.assertIn('05_VALIDACION_FEATURES',issue['node']);self.assertIn('06_SCORING',issue['node'])
            self.assertNotIn('retry-old',issue['run_id']);self.assertEqual(issue['unit'],'filas')
            self.assertTrue(issue['description']);self.assertTrue(issue['action'])
