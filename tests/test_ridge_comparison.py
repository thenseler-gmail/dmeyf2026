from pathlib import Path
import importlib.util,tempfile,unittest

@unittest.skipUnless(importlib.util.find_spec('sklearn'),'Requires imputation extra')
class ComparisonMathTests(unittest.TestCase):
    def test_equal_scores_auc_half_gain_and_band_use_the_same_frozen_cut(self):
        import numpy as np
        path=Path(__file__).resolve().parents[1]/'tools/compare_main_ridge_2019.py'
        spec=importlib.util.spec_from_file_location('ridge_comparison',path)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        ids=np.arange(6001,0,-1,dtype=np.int64)
        labels=np.where(ids<=100,'BAJA+2','CONTINUA')
        result,gain=module.metrics(labels,ids,np.ones(6001)*.5)
        self.assertEqual(result['auc_baja2'],.5)
        self.assertEqual(result['contacted_baja2_at_4500'],100)
        self.assertEqual(result['gain_at_4500'],100*1072500-4400*27500)
        self.assertEqual(result['mean_gain_band_3000_6000'],result['gain_at_4500'])
        self.assertEqual(gain[0],0)

if __name__=='__main__':unittest.main()
