"""PAQ SQL parity against frozen original MAIN functions; no NumPy required."""

from collections import Counter
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import duckdb

from churn_pipeline.database import install_catalog
from churn_pipeline.features import DuckDBFeatureReader, FeatureReader, HistoryMissing, load_plan
from churn_pipeline.validation import SchemaError


class PaqMainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root=Path(__file__).resolve().parents[1]
        cls.path=Path(cls.temp.name)/'churn.duckdb'
        cls.plan=load_plan(cls.root/'config/features_paq_main.json')
        cls.fixture=json.loads((cls.root/'tests/fixtures/features_paq_golden.json').read_text(encoding='utf-8'))
        install_catalog(cls.path,code_revision='synthetic-paq-test')
        fields=['foto_mes','numero_de_cliente',*cls.plan.raw_columns]
        with duckdb.connect(str(cls.path)) as db:
            db.executemany('INSERT INTO core.clientes_mes VALUES('+','.join('?' for _ in fields)+')',
                           [[row[name] for name in fields] for row in cls.fixture['input_rows']])
            counts=Counter(row['foto_mes'] for row in cls.fixture['input_rows'])
            db.executemany('INSERT INTO ops.ingestions VALUES (?,?,?,?,?,?,?,?,?)',
                           [(month,'synthetic','input','metadata','schema','code','config',count,'now') for month,count in sorted(counts.items())])

    def matrix(self,month,**kwargs):
        with DuckDBFeatureReader(self.path).rows(month,self.plan,**kwargs) as (cursor,summary):
            return list(cursor),summary

    def test_all_1653_columns_and_january_values_match_original_exactly(self):
        rows,summary=self.matrix(202001)
        self.assertEqual(summary['matrix_columns'],['numero_de_cliente',*self.fixture['columns']])
        self.assertEqual([row[0] for row in rows],self.fixture['ids'])
        self.assertEqual([list(row[1:]) for row in rows],self.fixture['expected'])
        self.assertEqual(len(self.plan.columns),1653)
        self.assertEqual(summary['required_months'],[202001,201912,201911,201910,201909,201908,201907,201906,201905,201904])

    def test_june_masks_and_missing_calendar_boundary_match_reference(self):
        with self.assertRaises(HistoryMissing):
            self.matrix(201906)
        rows,summary=self.matrix(201906,allow_missing_history=True)
        expected=self.fixture['additional_cases']['201906']
        self.assertEqual([row[0] for row in rows],expected['ids'])
        self.assertEqual([list(row[1:]) for row in rows],expected['expected'])
        self.assertTrue(summary['missing_history_months'])

    def test_report_validation_and_export_are_shared_with_b0(self):
        output=Path(self.temp.name)/'paq.csv'
        result=DuckDBFeatureReader(self.path).calculate(202001,self.plan,output=output)
        self.assertTrue(result['validation']['passed'])
        self.assertTrue(result['validation']['eligible_for_model_validation'])
        self.assertEqual(result['feature_count'],1653)
        self.assertEqual(result['validation']['model_contract_status'],'PENDING')
        self.assertTrue(output.is_file())

    def test_later_month_never_changes_existing_matrix(self):
        before=self.matrix(202001)[0]
        with duckdb.connect(str(self.path)) as db:
            db.execute('INSERT INTO core.clientes_mes(foto_mes,numero_de_cliente,mcomisiones) VALUES(202002,1,999999)')
        self.assertEqual(self.matrix(202001)[0],before)

    def test_unknown_recipe_or_sqlite_are_rejected(self):
        with self.assertRaises(SchemaError):
            DuckDBFeatureReader(self.path).calculate(202001,replace(self.plan,version='uninstalled'))
        with self.assertRaises(SchemaError):
            FeatureReader(Path(self.temp.name)/'unused.sqlite3').calculate(202001,self.plan)

    def test_reference_and_config_are_frozen_and_raw_is_not_rewritten(self):
        reference=self.root/'referencias/experimentos_main_4c661f5/features_original.py'
        provenance=json.loads((reference.parent/'PROCEDENCIA.json').read_text(encoding='utf-8'))
        sha=hashlib.sha256(reference.read_bytes()).hexdigest()
        self.assertEqual(sha,self.fixture['reference_sha256'])
        self.assertEqual(sha,provenance['reference_sha256'])
        with duckdb.connect(str(self.path),read_only=True) as db:
            value=db.execute('SELECT mcomisiones FROM core.clientes_mes WHERE foto_mes=201910 AND numero_de_cliente=1').fetchone()[0]
        source=next(row['mcomisiones'] for row in self.fixture['input_rows'] if row['foto_mes']==201910 and row['numero_de_cliente']==1)
        self.assertEqual(value,source)
