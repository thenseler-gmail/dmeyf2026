from copy import deepcopy
import csv
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import duckdb

from churn_pipeline.database import install_catalog, MIGRATIONS
from churn_pipeline.features.validation import client_digest
from churn_pipeline.releases import digest
from churn_pipeline.score_store import ScoreStore, ScoreConflict


class ScoreStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name); self.path=self.root/'churn.duckdb'
        install_catalog(self.path,code_revision='test')
        with duckdb.connect(str(self.path)) as db:
            db.execute('INSERT INTO core.clientes_mes(foto_mes,numero_de_cliente) VALUES (202001,1),(202001,9000000000000)')
            db.execute("INSERT INTO ops.ingestions VALUES (202001,'attempt','input','meta','schema','code','config',2,'now')")
        clients=client_digest([(1,),(9000000000000,)])
        self.artifact=self.root/'scores.csv'
        self.summary=dict(month=202001,strategy='main',release_id='main-v1',manifest_sha256='a'*64,
            plan_sha256='b'*64,score_semantics='weighted_binary_score_not_calibrated_baja2_probability',
            model_count=20,rows=2,code_version='test',output=str(self.artifact),
            source_ingestions=[dict(month=202001,rows=2,input_sha256='input',schema_sha256='schema')],
            validation=dict(passed=True,history_complete=True,model_contract_status='VERIFIED',
                rows=2,expected_rows=2,client_sha256=clients,expected_client_sha256=clients))
        self.write([(1,0.1),(9000000000000,0.7)])
        self.store=ScoreStore(self.path)

    def write(self,rows):
        with self.artifact.open('w',newline='') as f:
            writer=csv.writer(f); writer.writerow(['numero_de_cliente','score']); writer.writerows(rows)
        self.summary['output_sha256']=digest(self.artifact)

    def query(self,sql):
        with duckdb.connect(str(self.path),read_only=True) as db: return db.execute(sql).fetchall()

    def counts(self):
        return self.query('SELECT (SELECT count(*) FROM core.model_releases),'
            '(SELECT count(*) FROM core.score_batches),(SELECT count(*) FROM core.scores)')[0]

    def test_upgrade_preserves_existing_history(self):
        legacy=self.root/'legacy.duckdb'
        with patch('churn_pipeline.database.MIGRATIONS',MIGRATIONS[:8]):
            install_catalog(legacy,code_revision='old')
        with duckdb.connect(str(legacy)) as db:
            db.execute('INSERT INTO core.clientes_mes(foto_mes,numero_de_cliente) VALUES(201912,7)')
        applied=install_catalog(legacy,code_revision='new')
        self.assertEqual(applied,list(MIGRATIONS[8:]))
        with duckdb.connect(str(legacy),read_only=True) as db:
            self.assertEqual(db.execute('SELECT numero_de_cliente FROM core.clientes_mes').fetchall(),[(7,)])
            self.assertEqual(db.execute('SELECT count(*) FROM core.scores').fetchone()[0],0)
    def test_complete_batch_and_retry_are_idempotent(self):
        first=self.store.persist(self.summary)
        retry=self.store.persist(deepcopy(self.summary))
        self.assertEqual(first['status'],'STORED'); self.assertEqual(retry['status'],'ALREADY_STORED')
        self.assertEqual(first['score_batch_id'],retry['score_batch_id'])
        self.assertEqual(self.counts(),(1,1,2))
        self.assertEqual(self.query('SELECT numero_de_cliente,score FROM marts.scores ORDER BY 1'),[(1,0.1),(9000000000000,0.7)])
        self.assertEqual(self.query('SELECT clients,minimum,maximum FROM marts.score_summary'),[(2,0.1,0.7)])

    def test_conflicting_retry_does_not_overwrite(self):
        self.store.persist(self.summary)
        self.write([(1,0.9),(9000000000000,0.7)])
        with self.assertRaises(ScoreConflict): self.store.persist(self.summary)
        self.assertEqual(self.query('SELECT score FROM core.scores WHERE numero_de_cliente=1'),[(0.1,)])
        self.assertEqual(self.counts(),(1,1,2))

    def test_release_identity_is_immutable(self):
        self.store.persist(self.summary)
        self.summary['manifest_sha256']='c'*64
        with self.assertRaises(ScoreConflict): self.store.persist(self.summary)
        self.assertEqual(self.counts(),(1,1,2))

    def test_new_release_keeps_comparable_history(self):
        self.store.persist(self.summary)
        self.summary['release_id']='main-v2'; self.summary['manifest_sha256']='c'*64
        self.write([(1,0.9),(9000000000000,0.8)])
        self.store.persist(self.summary)
        self.assertEqual(self.counts(),(2,2,4))

    def test_invalid_scores_ids_duplicates_and_population_rollback(self):
        for rows in ([(1,'NaN'),(9000000000000,0.2)],[(1,-0.1),(9000000000000,0.2)],
                     [(1,1.1),(9000000000000,0.2)],[(1.1,0.2),(9000000000000,0.2)],
                     [(1,0.2),(1,0.3)],[(2,0.1),(9000000000000,0.2)],[(1,0.1)]):
            with self.subTest(rows=rows):
                self.write(rows)
                with self.assertRaises(ValueError): self.store.persist(self.summary)
                self.assertEqual(self.counts(),(0,0,0))

    def test_rejects_changed_artifact_and_source(self):
        self.artifact.write_text('altered')
        with self.assertRaises(ValueError): self.store.persist(self.summary)
        self.write([(1,0.1),(9000000000000,0.7)])
        self.summary['source_ingestions'][0]['input_sha256']='changed'
        with self.assertRaises(ScoreConflict): self.store.persist(self.summary)
        self.assertEqual(self.counts(),(0,0,0))

    def test_failure_after_header_insert_rolls_back_all_tables(self):
        real=duckdb.connect(str(self.path))
        class Broken:
            def __getattr__(self,name): return getattr(real,name)
            def execute(self,sql,*args,**kwargs):
                if sql.startswith('INSERT INTO core.scores'): raise RuntimeError('injected failure')
                return real.execute(sql,*args,**kwargs)
        with patch('duckdb.connect',return_value=Broken()):
            with self.assertRaises(RuntimeError): self.store.persist(self.summary)
        self.assertEqual(self.counts(),(0,0,0))

    def test_unapproved_model_or_partial_history_is_rejected(self):
        for field,value in [('model_contract_status','PENDING'),('history_complete',False),('passed',False)]:
            s=deepcopy(self.summary); s['validation'][field]=value
            with self.assertRaises(ValueError): self.store.persist(s)
        self.assertEqual(self.counts(),(0,0,0))


if __name__=='__main__': unittest.main()
