"""Temporal and economic invariants for the experimental policy evaluator."""
import importlib.util
from pathlib import Path
import unittest


class SendPolicyExperimentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec=importlib.util.spec_from_file_location('send_policy_experiment',
             Path(__file__).resolve().parents[1]/'tools/evaluate_send_policies.py')
        cls.mod=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.mod)

    def test_equal_scores_follow_customer_id(self):
        import numpy as np
        mask=self.mod.top(np.array([.5,.5,.5]),np.array([30,10,20]),2)
        np.testing.assert_array_equal(mask,[0,1,1])

    def test_regression_count_estimates_only_use_mature_months(self):
        import numpy as np
        from unittest.mock import patch
        data={m:dict(ids=np.arange(1000),score=np.linspace(0,1,1000),
                     y2=np.zeros(1000,dtype=int)) for m in range(201906,201911)}
        calls=[]
        def counts(peer,data,month,history):
            self.assertTrue(all(h<=self.mod.restar_meses(month,2) for h in history))
            calls.append(month)
            return [10,5]
        with patch.object(self.mod,'estimate_counts',side_effect=counts):
            model,report=self.mod.fit_regression(None,data)
        self.assertEqual(calls,[201908,201909,201910])
        self.assertEqual(report['training_months'],calls)
        self.assertTrue(model['exploratory_few_months'])

    def test_no_regression_result_without_required_history(self):
        model,report=self.mod.fit_regression(None,{})
        self.assertIsNone(model)
        self.assertEqual(report['status'],'INSUFFICIENT_HISTORY')

    def test_extended_bank_removes_july_raw_and_derived_masks(self):
        import json
        root=Path(__file__).resolve().parents[1]
        spec=importlib.util.spec_from_file_location('policy_bank_macro',root/'experimentos/01_banco_2019/03_banco.py')
        bank=importlib.util.module_from_spec(spec); spec.loader.exec_module(bank)
        text=(root/'src/churn_pipeline/sql/duckdb/012_narrow_rank_paq.sql').read_text(encoding='utf-8')
        plan=json.loads((root/'config/features_paq_main.json').read_text(encoding='utf-8'))
        result,changed=bank.macro_sin_mascaras(text,list(range(201906,201911)),plan)
        for group in bank.LISTA_IN.findall(result):
            self.assertFalse(set(group.split(',')) & set(map(str,range(201906,201911))))
        self.assertIn('greatest("Master_fultimo_cierre","Visa_fultimo_cierre") END AS',text)
        self.assertIn('greatest("Master_fultimo_cierre","Visa_fultimo_cierre") AS',result)


if __name__=='__main__': unittest.main()
