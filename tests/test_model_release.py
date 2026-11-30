import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec=importlib.util.spec_from_file_location('model_release',Path(__file__).resolve().parents[1]/'tools/model_release.py')
release=importlib.util.module_from_spec(spec); spec.loader.exec_module(release)


class ModelReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.source=self.root/'source'; self.source.mkdir()
        self.plan=self.root/'plan.json'
        plan={'columns':['x','y']}
        self.plan.write_text(json.dumps(plan))
        native=self.source/'model_17.txt'
        # Header fixture tests packaging only; not evidence of model training.
        native.write_text('tree\nobjective=binary sigmoid:1\nfeature_names=x y\nTree=0\n')
        m=dict(schema_version=1,release_id='test-v1',training_months=[201903],source_months=[201903],
               feature_plan=plan,feature_plan_sha256=hashlib.sha256(release.canonical(plan).encode()).hexdigest(),
               aggregation='arithmetic_mean',campaign_policy=None,environment={'lightgbm':'4.7.0'},seeds=[17])
        signature=hashlib.sha256(release.canonical(m).encode()).hexdigest()
        self.manifest=dict(m,training_signature=signature,status='TRAINED_NOT_ACTIVATED',
            models=[dict(seed=17,file='model_17.txt',sha256=release.digest(native),roundtrip_exact=True)])
        self.write()

    def write(self):
        (self.source/'manifest.json').write_text(json.dumps(self.manifest))

    def resign(self):
        p={k:v for k,v in self.manifest.items() if k not in ('training_signature','status','models')}
        self.manifest['training_signature']=hashlib.sha256(release.canonical(p).encode()).hexdigest()
        self.write()

    def test_install_is_immutable_and_idempotent(self):
        target=release.install(self.source,self.root/'prod',self.plan)
        self.assertEqual(release.install(self.source,self.root/'prod',self.plan),target)
        self.assertEqual(release.verify(target,self.plan)['release_id'],'test-v1')
        self.assertFalse((self.root/'prod/state/model_registry.json').exists())
        self.manifest['models'][0]['seconds']=999; self.write()
        with self.assertRaises(ValueError): release.install(self.source,self.root/'prod',self.plan)

    def test_rejects_modified_weight(self):
        (self.source/'model_17.txt').write_text('corrupted')
        with self.assertRaisesRegex(ValueError,'checksum'): release.verify(self.source,self.plan)

    def test_rejects_feature_order_mismatch(self):
        self.plan.write_text(json.dumps({'columns':['y','x']}))
        with self.assertRaisesRegex(ValueError,'Feature plan'): release.verify(self.source,self.plan)

    def test_rejects_future_and_unlabeled_training(self):
        for month in (201912,202001):
            with self.subTest(month=month):
                self.manifest['training_months']=[month]; self.resign()
                with self.assertRaisesRegex(ValueError,'Training period'): release.verify(self.source,self.plan)

    def test_rejects_path_escape(self):
        self.manifest['models'][0]['file']='../model_17.txt'; self.write()
        with self.assertRaisesRegex(ValueError,'Invalid model'): release.verify(self.source,self.plan)

    def test_rejects_incomplete_ensemble(self):
        self.manifest['seeds']=[17,23]; self.resign()
        with self.assertRaisesRegex(ValueError,'ensemble'): release.verify(self.source,self.plan)

    def test_rejects_metadata_edit(self):
        self.manifest['training_months']=[201904]; self.write()
        with self.assertRaises(ValueError): release.verify(self.source,self.plan)

    def test_rejects_native_wrong_features(self):
        native=self.source/'model_17.txt'
        native.write_text('objective=binary sigmoid:1\nfeature_names=y x\nTree=0\n')
        self.manifest['models'][0]['sha256']=release.digest(native); self.write()
        with self.assertRaisesRegex(ValueError,'Native model'): release.verify(self.source,self.plan)


if __name__=='__main__': unittest.main()
