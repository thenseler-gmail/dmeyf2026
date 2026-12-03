from collections import Counter
import importlib.util,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import duckdb
from churn_pipeline.database import install_catalog
from churn_pipeline.features import load_plan,DuckDBFeatureReader
from churn_pipeline.ridge import RidgeArtifact,fit_from_database,prepare_imputation

@unittest.skipUnless(importlib.util.find_spec('sklearn'),'Requires imputation extra')
class RidgeDuckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.addClassCleanup(cls.temp.cleanup)
        cls.root=Path(cls.temp.name);project=Path(__file__).resolve().parents[1]
        cls.plan=load_plan(project/'config/features_paq_main.json');cls.db=cls.root/'source.duckdb'
        fixture=json.loads((project/'tests/fixtures/features_paq_golden.json').read_text())
        install_catalog(cls.db,code_revision='ridge-test')
        fields=['foto_mes','numero_de_cliente',*cls.plan.raw_columns]
        with duckdb.connect(str(cls.db)) as db:
            db.executemany('INSERT INTO core.clientes_mes VALUES('+','.join('?' for _ in fields)+')',
                [[r[c] for c in fields] for r in fixture['input_rows']])
            db.execute('INSERT INTO core.clientes_mes(foto_mes,numero_de_cliente,active_quarter) VALUES (201911,7777777777,2),(202001,7777777777,4)')
            counts=db.execute('SELECT foto_mes,count(*) FROM core.clientes_mes GROUP BY 1 ORDER BY 1').fetchall()
            db.executemany('INSERT INTO ops.ingestions VALUES (?,?,?,?,?,?,?,?,?)',
                [(m,'synthetic','input','metadata','schema','code','config',n,'now') for m,n in counts])
        cls.artifact=cls.root/'artifact'
        cls.fit=fit_from_database(cls.db,cls.plan,[201904,201905,201906,201907,201908,201909,201910],
            cls.artifact,sample_size=40,max_iter=2,neighbors=3)

    def matrix(self,cache=None):
        with DuckDBFeatureReader(self.db,imputation_cache=cache,threads=1).rows(202001,self.plan) as (rows,meta):
            return list(rows),meta

    def test_real_transform_before_calendar_lags_raw_preserved_and_cache_idempotent(self):
        report=prepare_imputation(self.db,202001,self.plan,self.artifact,self.root/'cache_ok')
        self.assertFalse(report['fallback_used'],report)
        self.assertGreater(report['changed_values'],0)
        rows,meta=self.matrix(report['cache']);row=next(r for r in rows if r[0]==7777777777)
        columns=meta['matrix_columns']
        self.assertIsNone(row[columns.index('active_quarter_lag1')])
        self.assertEqual(row[columns.index('active_quarter_lag2')],2)
        self.assertEqual(len(columns),1654)
        with duckdb.connect(str(self.db),read_only=True) as db:
            self.assertIsNone(db.execute('SELECT mrentabilidad FROM core.clientes_mes WHERE foto_mes=202001 AND numero_de_cliente=7777777777').fetchone()[0])
        with duckdb.connect(report['cache']['path'],read_only=True) as db:
            self.assertEqual(db.execute('SELECT active_quarter__was_missing,active_quarter__imputed,mrentabilidad__was_missing,mrentabilidad__imputed FROM imputed_values WHERE foto_mes=202001 AND numero_de_cliente=7777777777').fetchone(),(False,False,True,True))
        again=prepare_imputation(self.db,202001,self.plan,self.artifact,self.root/'cache_ok')
        self.assertTrue(again['cache_hit']);self.assertEqual(again['transform_seconds'],0)

    def test_partial_transform_failure_discards_route_and_reproduces_native_features(self):
        native,_=self.matrix();original=RidgeArtifact.transform;calls=[0]
        def fail_second(instance,values):
            calls[0]+=1
            if calls[0]==2:raise RuntimeError('synthetic transform failure')
            return original(instance,values)
        with patch.object(RidgeArtifact,'transform',autospec=True,side_effect=fail_second):
            report=prepare_imputation(self.db,202001,self.plan,self.artifact,self.root/'cache_fail')
        self.assertTrue(report['fallback_used']);self.assertIsNone(report['cache'])
        fallback,_=self.matrix(report['cache']);self.assertEqual(native,fallback)
        self.assertEqual(report['issues'][0]['code'],'IMPUTATION_SKIPPED_FALLBACK_NATIVE')

    def test_identity_treatment_preserves_all_native_features_exactly(self):
        import numpy as np
        def identity(instance, values):
            missing=np.isnan(values)
            return values.copy(),missing,np.zeros_like(missing)
        with patch.object(RidgeArtifact,'transform',autospec=True,side_effect=identity):
            report=prepare_imputation(self.db,202001,self.plan,self.artifact,self.root/'cache_identity')
        self.assertFalse(report['fallback_used'],report)
        native,native_meta=self.matrix()
        treated,treated_meta=self.matrix(report['cache'])
        self.assertEqual(native_meta['matrix_columns'],treated_meta['matrix_columns'])
        self.assertEqual(native,treated)

    def test_fit_only_uses_requested_2019_months(self):
        self.assertEqual(self.fit['training_months'],[201904,201905,201906,201907,201908,201909,201910])
        with self.assertRaises(ValueError):fit_from_database(self.db,self.plan,[202001],self.root/'invalid')

if __name__=='__main__':unittest.main()
