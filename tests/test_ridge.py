import hashlib,importlib.util,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch

from churn_pipeline.ridge import RidgeArtifact,prepare_imputation
from churn_pipeline.ingestion.duckdb import read_duckdb_sql

@unittest.skipUnless(importlib.util.find_spec('sklearn'),'Requires imputation extra')
class RidgeTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.path=self.root/'artifact'
        self.columns=['a','b','empty']
        self.x=np.array([[1,2,np.nan],[2,np.nan,np.nan],[3,6,np.nan],[4,8,np.nan]],dtype=np.float32)
        self.metadata=dict(base_plan_sha256='b'*64,training_months=[201903],
            cleaning_sql_sha256=hashlib.sha256(read_duckdb_sql('012_narrow_rank_paq.sql').encode()).hexdigest())

    def fitted(self):
        RidgeArtifact.fit(self.x,self.columns,self.metadata,self.path,max_iter=2,neighbors=2)
        return RidgeArtifact.load(self.path,self.columns,'b'*64)

    def test_fit_roundtrip_preserves_observed_and_reports_actual_flags(self):
        import numpy as np
        model=self.fitted()
        with patch.object(model.imputer,'fit',side_effect=AssertionError('No online fit')):
            result,missing,filled=model.transform(self.x)
        self.assertTrue(np.array_equal(result[~np.isnan(self.x)],self.x[~np.isnan(self.x)]))
        self.assertTrue(np.isfinite(result).all());self.assertTrue(filled[1,1])
        self.assertFalse(filled[0,0]);self.assertEqual(result.dtype,np.float32)
        self.assertTrue((missing==np.isnan(self.x)).all())
        self.assertEqual(model.manifest['empty_fit_columns'],['empty'])

    def test_corrupt_artifact_and_column_order_are_rejected_before_loading(self):
        self.fitted()
        with self.assertRaises(ValueError):RidgeArtifact.load(self.path,['b','a','empty'],'b'*64)
        with self.assertRaises(ValueError):RidgeArtifact.load(self.path,self.columns,'b'*64,expected_sha='0'*64)
        with (self.path/'imputer.joblib').open('ab') as f:f.write(b'altered')
        with self.assertRaises(ValueError):RidgeArtifact.load(self.path,self.columns,'b'*64)

    def test_input_validation_and_immutable_fit(self):
        import numpy as np
        model=self.fitted()
        with self.assertRaises(ValueError):model.transform([[1,np.inf,2]])
        with self.assertRaises(ValueError):model.transform([[1,2]])
        with self.assertRaises(ValueError):RidgeArtifact.fit(self.x,self.columns,self.metadata,self.path,max_iter=1)

    def test_missing_artifact_is_warning_not_blocking(self):
        from types import SimpleNamespace
        plan=SimpleNamespace(raw_columns=self.columns,sha256='b'*64)
        report=prepare_imputation(self.root/'unused.duckdb',202001,plan,self.path,self.root/'cache')
        self.assertTrue(report['passed']);self.assertTrue(report['fallback_used'])
        self.assertFalse(report['imputation_applied']);self.assertIsNone(report['cache'])
        self.assertEqual(report['issues'][0]['severity'],'WARNING')

if __name__=='__main__':unittest.main()
