import csv
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec=importlib.util.spec_from_file_location('combine_main',Path(__file__).resolve().parents[1]/'tools/combine_main_trained_ridge.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)


class CombineMainTests(unittest.TestCase):
    def make(self,root,months):
        root.mkdir()
        protocol=dict(recipe={'max_iter':10},columns=['x'],base_plan_sha256='same',seeds=[1],target={'weight':3},
            contact_reference=4500,scope='same',production_activated=False,
            folds={str(m):list(range(201903,m-1)) for m in months})
        results=[dict(month=m,training_months=protocol['folds'][str(m)],
            ensembles={'native':{'gain_at_4500':100},'imputed':{'gain_at_4500':110}}) for m in months]
        (root/'PROTOCOL.json').write_text(json.dumps(protocol))
        (root/'SOURCE.json').write_text('{"source_sha":"same"}')
        (root/'FINAL_RESULT.json').write_text(json.dumps(dict(status='COMPLETED_MAIN_RETRAINED_RIDGE_FLAGS_EXPLORATORY_2019',
            production_activated=False,results=results,native_total=100*len(months),imputed_total=110*len(months))))
        with (root/'curves.csv').open('w',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=['month','contacts','native','imputed','candidate_without_imputation'])
            writer.writeheader()
            for m in months:writer.writerow(dict(month=m,contacts=4500,native=100,imputed=110,candidate_without_imputation=90))
        return root

    def test_disjoint_months_merge_once_and_preserve_six_fold_contract(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);a=self.make(root/'old',[201909,201910]);b=self.make(root/'new',list(range(201905,201909)))
            module.combine([a,b],root/'combined')
            result=json.loads((root/'combined/FINAL_RESULT.json').read_text())
            self.assertEqual([r['month'] for r in result['results']],list(range(201905,201911)))
            self.assertEqual((result['native_total'],result['imputed_total']),(600,660))
            with self.assertRaises(ValueError):module.combine([a,a,b],root/'duplicates')

    def test_changed_recipe_or_curve_anchor_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);a=self.make(root/'old',[201909,201910]);b=self.make(root/'new',list(range(201905,201909)))
            p=json.loads((b/'PROTOCOL.json').read_text());p['recipe']['max_iter']=20
            (b/'PROTOCOL.json').write_text(json.dumps(p))
            with self.assertRaises(ValueError):module.combine([a,b],root/'changed')
            p['recipe']['max_iter']=10;(b/'PROTOCOL.json').write_text(json.dumps(p))
            (b/'curves.csv').write_text((b/'curves.csv').read_text().replace(',100,110,',',99,110,'))
            with self.assertRaises(ValueError):module.combine([a,b],root/'badcurve')


if __name__=='__main__':unittest.main()
