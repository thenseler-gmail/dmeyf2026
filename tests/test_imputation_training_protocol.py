import importlib.util
import json
from pathlib import Path
import unittest


class ImputationTrainingProtocolTests(unittest.TestCase):
    def setUp(self):
        root=Path(__file__).resolve().parents[1]
        spec=importlib.util.spec_from_file_location('trained_imputation',root/'experimentos/04_imputacion_entrenada/comparar.py')
        self.module=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.module)
        self.config=json.loads((self.module.PEER/'config.json').read_text())
        self.selection=json.loads((self.module.PEER/'seleccion.json').read_text())
        self.protocol=json.loads((root/'experimentos/04_imputacion_entrenada/protocolo.json').read_text())

    def test_exact_peer_code_and_frozen_temporal_contract(self):
        self.assertEqual(len(self.module.verify_resources()),64)
        self.module.validate_protocol(self.config,self.selection,self.protocol)
        self.config['train_months'].append(201910)
        with self.assertRaises(ValueError):self.module.validate_protocol(self.config,self.selection,self.protocol)

    def test_no_optimization_of_campaign_on_test(self):
        self.selection['n_selected_valid']=4500
        with self.assertRaises(ValueError):self.module.validate_protocol(self.config,self.selection,self.protocol)

    def test_distinguishes_seed_mean_from_ensemble_gain(self):
        mean=self.protocol['published_seed_mean_gain'];ensemble=self.protocol['published_ensemble_gain']
        self.assertAlmostEqual(mean['E5']-mean['E0'],5170000)
        self.assertEqual(ensemble['E5']-ensemble['E0'],9900000)
