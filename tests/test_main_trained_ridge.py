import importlib.util
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

spec=importlib.util.spec_from_file_location('trained_main_ridge',Path(__file__).resolve().parents[1]/'tools/compare_main_trained_ridge_2019.py')
experiment=importlib.util.module_from_spec(spec);spec.loader.exec_module(experiment)


class TrainedMainRidgeTests(unittest.TestCase):
    def test_expansion_keeps_t_minus_two_and_rejects_2020_or_duplicates(self):
        self.assertEqual(experiment.evaluation_months([201905,201906,201907,201908]),[201905,201906,201907,201908])
        self.assertEqual(experiment.training_months(201905),[201903])
        self.assertEqual(experiment.training_months(201908),[201903,201904,201905,201906])
        self.assertEqual(experiment.training_months(201910),[201903,201904,201905,201906,201907,201908])
        for invalid in ([],[201904],[201911],[202001],[201905,201905],[201908,201905]):
            with self.assertRaises(ValueError):experiment.evaluation_months(invalid)

    def test_calendar_flags_reappearance_year_boundary_and_signed_delta(self):
        import pandas as pd
        original=pd.DataFrame(dict(foto_mes=[201911,201912,202001,202001],numero_de_cliente=[1,1,1,2],
            x=[np.nan,4.,np.nan,3.]))
        panel=experiment.flag_panel(original,['x'])
        result=experiment.flags_for_month(panel,202001,[1,2])
        np.testing.assert_equal(result[0],[1,0,1,1,0])
        np.testing.assert_equal(result[1],[0,np.nan,np.nan,np.nan,np.nan])
        # December: previously absent becomes observed, signed delta must be -1.
        np.testing.assert_equal(experiment.flags_for_month(panel,201912,[1])[0],
                                [0,1,np.nan,-1,np.nan])
        self.assertEqual(list(panel.x__was_missing),[1,0,1,0])

    def test_missing_calendar_month_is_not_previous_observation(self):
        import pandas as pd
        original=pd.DataFrame(dict(foto_mes=[201901,201903],numero_de_cliente=[7,7],x=[4.,np.nan]))
        panel=experiment.flag_panel(original,['x'])
        np.testing.assert_equal(experiment.flags_for_month(panel,201903,[7])[0],
                                [1,np.nan,0,np.nan,1])
        with self.assertRaises(ValueError):experiment.flags_for_month(panel,201903,[8])

    def test_main_candidate_schema_and_invalid_duplicate_keys(self):
        import pandas as pd
        from churn_pipeline.features import load_plan
        plan=load_plan(Path(__file__).resolve().parents[1]/'config/features_paq_main.json')
        names=list(plan.columns)+experiment.flag_names(plan.raw_columns)
        self.assertEqual(len(names),2413);self.assertEqual(len(set(names)),2413)
        duplicate=pd.DataFrame(dict(foto_mes=[201901,201901],numero_de_cliente=[1,1],x=[np.nan,4.]))
        with self.assertRaises(ValueError):experiment.flag_panel(duplicate,['x'])

    def test_imputer_fit_never_uses_evaluation_rows_and_keeps_peer_parameters(self):
        import duckdb
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'state').mkdir();(root/'SOURCE.json').write_text('{}')
            database=root/'state/validation.duckdb'
            with duckdb.connect(str(database)) as db:
                db.execute('CREATE TABLE base(foto_mes INT, numero_de_cliente BIGINT,x FLOAT)')
                db.execute('INSERT INTO base VALUES (201903,1,NULL),(201904,2,5),(201910,3,999999)')
            plan=SimpleNamespace(raw_columns=['x'],sha256='test-plan')
            def query(plan,months):
                return 'SELECT * FROM base WHERE foto_mes IN ('+','.join('?' for _ in months)+')'
            with patch.object(experiment,'clean_query',query),patch.object(experiment.RidgeArtifact,'fit',return_value={}) as fit:
                experiment.fit_peer_recipe(database,plan,[201903,201904],root/'imputer')
            values,columns,metadata,output=fit.call_args.args
            self.assertEqual(values.shape,(2,1));self.assertFalse(np.any(values==999999))
            self.assertEqual(metadata['training_months'],[201903,201904])
            self.assertEqual(fit.call_args.kwargs,dict(max_iter=10,neighbors=25,seed=100003))


if __name__=='__main__':unittest.main()
