from contextlib import contextmanager
from dataclasses import asdict
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from churn_pipeline.features.plan import FeaturePlan
from churn_pipeline.features.validation import MatrixValidationError, client_digest
from churn_pipeline.releases import canonical, digest
from churn_pipeline.scoring import NativeEnsemble, score_matrix, score_month


class Reader:
    def __init__(self, rows, directory):
        self.data=rows
        self.path=Path(directory)/'fake.duckdb'
        self.expected_clients=client_digest([(1,),(2,),(3,)])
        self.columns=['numero_de_cliente','x']
        self.missing=[]

    @contextmanager
    def rows(self, month, plan, **options):
        yield iter(self.data), dict(matrix_columns=self.columns,rows=3,
            expected_client_sha256=self.expected_clients,missing_history_months=self.missing,
            source_ingestions=[{'month':month,'input_sha256':'source'}])


class Predictor:
    def __init__(self,plan):
        self.plan_sha256=plan.sha256
        self.manifest_sha256='a'*64
        self.manifest=dict(release_id='test-v1',strategy='test',models=[{},{}],
            target={'score_semantics':'weighted_binary_score_not_calibrated_baja2_probability'})
        self.batches=[]

    def predict(self,values):
        self.batches.append(values)
        return [0.2 if row[0] is None else row[0]/10 for row in values]


class ScoringTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.plan=FeaturePlan(('x',),('x',),('x',),{})
        self.reader=Reader([(1,1.0),(2,None),(3,3.0)],self.root)
        self.predictor=Predictor(self.plan)
        self.output=self.root/'scores.csv'

    def score(self,**kwargs):
        return score_month(self.reader,202001,self.plan,self.predictor,self.output,batch_size=2,**kwargs)

    def test_streams_batches_and_preserves_ids_missing_and_order(self):
        report=self.score()
        self.assertEqual(self.predictor.batches, [[(1.0,),(None,)],[(3.0,)]])
        with self.output.open(newline='') as f: rows=list(csv.reader(f))
        self.assertEqual(rows,[['numero_de_cliente','score'],['1','0.1'],['2','0.2'],['3','0.3']])
        self.assertEqual(report['validation']['model_contract_status'],'VERIFIED')
        self.assertEqual(report['rows'],3)
        self.assertFalse(report['campaign_generated'])
        self.assertAlmostEqual(report['score_profile']['mean'],0.2)
        self.assertEqual(report['output_sha256'],digest(self.output))

    def test_bad_prediction_preserves_previous_artifact_and_removes_temp(self):
        for invalid in ([float('nan')]*2,[float('inf')]*2,[-0.1]*2,[1.1]*2,[True]*2,[0.5]):
            with self.subTest(invalid=invalid):
                self.output.write_text('old')
                self.predictor.predict=lambda values: invalid
                with self.assertRaises(ValueError): self.score()
                self.assertEqual(self.output.read_text(),'old')
                self.assertFalse(list(self.root.glob('*.tmp')))

    def test_late_client_coverage_mismatch_prevents_publication(self):
        self.reader.data[-1]=(4,3.0)
        with self.assertRaises(MatrixValidationError): self.score()
        self.assertFalse(self.output.exists())

    def test_invalid_matrix_stops_before_backend(self):
        for rows in ([(1,float('inf'))],[(1,'bad')],[(1,1.0),(1,2.0)],[(1,1.0,2.0)]):
            self.reader.data=rows
            with self.assertRaises(MatrixValidationError): self.score()
            self.assertFalse(self.output.exists())

    def test_rejects_partial_history_and_wrong_plan(self):
        self.reader.missing=[201912]
        with self.assertRaises(ValueError): self.score()
        self.reader.missing=[]
        self.predictor.plan_sha256='other'
        with self.assertRaises(ValueError): self.score()

    def test_constant_score_is_observable_warning(self):
        self.predictor.predict=lambda values:[0.5]*len(values)
        report=self.score()
        self.assertIn('CONSTANT_SCORE',[i['code'] for i in report['validation']['issues']])

    def test_database_cannot_be_output(self):
        self.output=self.reader.path
        with self.assertRaises(ValueError): self.score()


@unittest.skipUnless(importlib.util.find_spec('numpy'), 'Requires numpy')
class MatrixScoringTests(unittest.TestCase):
    """Etapa 22: puntuar desde las columnas guardadas escribe lo mismo que puntuar leyendo la base."""

    def setUp(self):
        import numpy as np
        self.np=np
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.plan=FeaturePlan(('x',),('x',),('x',),{})
        self.reader=Reader([(1,1.0),(2,None),(3,3.0)],self.root)

        class NumpyPredictor(Predictor):
            numpy=np
            def predict(inner,values):
                values=np.asarray(values,dtype=np.float32); inner.batches.append(values.shape)
                return [0.2 if np.isnan(row[0]) else float(row[0])/10 for row in values]
        self.predictor=NumpyPredictor(self.plan)

        class Sink:
            def __init__(inner,rows): inner.ids=[]; inner.parts=[]; inner.validation=None
            def add(inner,ids,matrix): inner.ids+=list(ids); inner.parts.append(np.array(matrix))
            def keep_validation(inner,validation): inner.validation=validation
        self.sinks=[]
        def factory(rows):
            self.sinks.append(Sink(rows)); return self.sinks[-1]
        self.factory=factory

    def built(self):
        report=score_month(self.reader,202001,self.plan,self.predictor,self.root/'leyendo.csv',
                           batch_size=2,sink_factory=self.factory)
        sink=self.sinks[-1]
        return report,self.np.array(sink.ids,dtype=self.np.int64),self.np.vstack(sink.parts),sink.validation

    def test_same_csv_report_and_batches_as_score_month(self):
        report,ids,matrix,validation=self.built()
        self.assertEqual(validation['model_contract_status'],'PENDING')   # antes de lo que agrega cada modelo
        self.predictor.batches.clear()
        again=score_matrix(ids,matrix,202001,self.plan,self.predictor,self.root/'tabla.csv',batch_size=2,
                           validation=validation,source_ingestions=report['source_ingestions'])
        self.assertEqual(self.predictor.batches,[(2,1),(1,1)])
        self.assertEqual((self.root/'tabla.csv').read_bytes(),(self.root/'leyendo.csv').read_bytes())
        for key in ('output','seconds'): report.pop(key); again.pop(key)
        self.assertEqual(again,report)

    def test_rejects_other_shape_failed_validation_and_bad_scores(self):
        report,ids,matrix,validation=self.built()
        args=dict(validation=validation,source_ingestions=report['source_ingestions'])
        out=self.root/'tabla.csv'
        with self.assertRaises(ValueError): score_matrix(ids[:2],matrix,202001,self.plan,self.predictor,out,**args)
        with self.assertRaises(MatrixValidationError):
            score_matrix(ids,matrix,202001,self.plan,self.predictor,out,
                         validation=dict(validation,eligible_for_model_validation=False),
                         source_ingestions=report['source_ingestions'])
        self.predictor.predict=lambda values:[1.5]*len(values)
        with self.assertRaises(ValueError): score_matrix(ids,matrix,202001,self.plan,self.predictor,out,**args)
        self.assertFalse(out.exists()); self.assertFalse(list(self.root.glob('*.tmp')))
        self.assertEqual(validation['model_contract_status'],'PENDING')   # no se modifica el dictamen recibido


@unittest.skipUnless(importlib.util.find_spec('numpy') and importlib.util.find_spec('lightgbm'),
                     'Requires optional inference dependencies')
class NativeScoringTests(unittest.TestCase):
    def test_native_manual_tree_missing_and_float32_without_training(self):
        # Public, manually defined one-leaf tree. No learned weights or training.
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            plan=FeaturePlan(('x',),('x',),('x',),{})
            data=json.loads(json.dumps(asdict(plan)))
            plan_path=root/'plan.json'; plan_path.write_text(json.dumps(data))
            tree='''Tree=0
num_leaves=1
num_cat=0
split_feature=
split_gain=
threshold=
decision_type=
left_child=
right_child=
leaf_value=0
leaf_weight=0
leaf_count=1
internal_value=
internal_weight=
internal_count=
is_linear=0
shrinkage=1

'''
            model=root/'model_17.txt'
            model.write_text('tree\nversion=v4\nnum_class=1\nnum_tree_per_iteration=1\nlabel_index=0\nmax_feature_idx=0\nobjective=binary sigmoid:1\nfeature_names=x\nfeature_infos=none\ntree_sizes='+str(len(tree.encode()))+'\n\n'+tree+'end of trees\n',newline='\n')
            provenance=dict(schema_version=1,release_id='manual-test',strategy='test',
                training_months=[201903],source_months=[201903],feature_plan=data,
                feature_plan_sha256=hashlib.sha256(canonical(data).encode()).hexdigest(),
                aggregation='arithmetic_mean',campaign_policy=None,seeds=[17],num_boost_round=1,
                target=dict(positive=['BAJA+1','BAJA+2'],weight_baja2=3,
                    score_semantics='weighted_binary_score_not_calibrated_baja2_probability'),
                environment=dict(lightgbm='4.7.0'))
            manifest=dict(provenance,status='TRAINED_NOT_ACTIVATED',
                training_signature=hashlib.sha256(canonical(provenance).encode()).hexdigest(),
                models=[dict(seed=17,file=model.name,sha256=digest(model),roundtrip_exact=True)])
            (root/'manifest.json').write_text(json.dumps(manifest))
            predictor=NativeEnsemble(root,plan_path,threads=1)
            self.assertEqual(predictor.predict([(None,),(1.0,)]),[0.5,0.5])
            second=root/'model_23.txt'
            second.write_text(model.read_text().replace('leaf_value=0','leaf_value=2'),newline='\n')
            provenance['seeds']=[17,23]
            manifest.update(seeds=[17,23],training_signature=hashlib.sha256(canonical(provenance).encode()).hexdigest())
            manifest['models'].append(dict(seed=23,file=second.name,sha256=digest(second),roundtrip_exact=True))
            (root/'manifest.json').write_text(json.dumps(manifest))
            predictor=NativeEnsemble(root,plan_path,threads=1)
            expected=(0.5+1/(1+__import__('math').exp(-2)))/2
            self.assertAlmostEqual(predictor.predict([(1.0,)])[0],expected)
            import numpy as np
            from unittest.mock import Mock
            predictor.models=[Mock(predict=Mock(return_value=np.array([float('nan')])))]
            with self.assertRaises(ValueError): predictor.predict([(1.0,)])


if __name__=='__main__': unittest.main()
