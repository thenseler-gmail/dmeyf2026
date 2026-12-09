import copy
import json
from pathlib import Path
import unittest

import duckdb
import test_score_store as fixtures
from churn_pipeline.campaign import CampaignStore,load_policy
from churn_pipeline.features.validation import client_digest
from churn_pipeline.workflow import marketing_list


class AdaptiveSendTests(unittest.TestCase):
    write=fixtures.ScoreStoreTests.write
    query=fixtures.ScoreStoreTests.query

    def setUp(self):
        fixtures.ScoreStoreTests.setUp(self)
        self.summary['strategy']='tp_main_optuna27'
        self.summary['rows']=101
        self.summary['source_ingestions'][0]['rows']=101
        digest=client_digest([(k,) for k in range(1,102)])
        self.summary['validation'].update(rows=101,expected_rows=101,client_sha256=digest,expected_client_sha256=digest)
        with duckdb.connect(str(self.path)) as db:
            db.execute('DELETE FROM core.clientes_mes')
            db.execute('INSERT INTO core.clientes_mes(foto_mes,numero_de_cliente) SELECT 202001,i FROM range(1,102) x(i)')
            db.execute('UPDATE ops.ingestions SET rows=101')
        self.write([(i,(102-i)/102) for i in range(1,102)])
        self.batch=self.store.persist(self.summary)['score_batch_id']
        self.policy=load_policy(Path(__file__).resolve().parents[1]/'config/send_main_adaptive_trial.json')
        self.policy['bootstrap_history']=[]

    def history(self,month,label_as_of,positives=3):
        with duckdb.connect(str(self.path)) as db:
            sid=f'history-{month}'; cid=f'campaign-{month}'; fid=f'labels-{month}'
            db.execute('''INSERT INTO core.score_batches(score_batch_id,month,strategy,release_id,
                source_sha256,source_json,artifact_sha256,client_sha256,rows,code_version)
                VALUES(?,?,'tp_main_optuna27','main-v1','x','{}','x','x',101,'test')''',[sid,month])
            db.execute('INSERT INTO core.scores SELECT ?,i,(102-i)/102.0 FROM range(1,102) x(i)',[sid])
            db.execute("INSERT INTO core.campaign_batches(campaign_id,score_batch_id,policy_id,policy_sha256,policy_json,rows,sends) VALUES(?,?,'old','old','{}',101,3)",[cid,sid])
            db.execute("INSERT INTO core.delivery_campaigns VALUES(?,'tp_main_optuna27',?,true)",[month,cid])
            db.execute("INSERT INTO core.feedback_batches(feedback_id,month,label_as_of,labels_sha256,source_json,rows) VALUES(?,?,?,'x','{}',101)",[fid,month,label_as_of])
            db.execute("INSERT INTO core.feedback_labels SELECT ?,i,CASE WHEN i<=? THEN 'BAJA+2' ELSE 'CONTINUA' END FROM range(1,102) x(i)",[fid,positives])

    def apply(self):
        return CampaignStore(self.path).apply(self.batch,self.policy,self.root/'adaptive.csv')

    def test_no_history_falls_back_and_explains(self):
        r=self.apply()
        self.assertEqual(r['sends'],101)
        self.assertEqual(r['adaptive_decision']['warning'],'ADAPTIVE_HISTORY_UNAVAILABLE')

    def test_uses_mature_history_and_ignores_future_targets(self):
        self.history(201910,201912)
        self.history(201911,202002,positives=8) # Month eligible, but its feedback not available in January.
        self.history(201912,202002,positives=8) # Too recent, regardless of labels.
        r=self.apply()
        self.assertEqual(r['sends'],3)
        self.assertEqual(r['adaptive_decision']['history_months'],[201910])
        self.assertEqual(self.query('SELECT numero_de_cliente FROM core.campaign_decisions WHERE enviar=1 ORDER BY 1'),[(1,),(2,),(3,)])

    def test_replay_and_provisional_remain_identical_after_new_feedback(self):
        self.history(201910,201912)
        store=CampaignStore(self.path)
        prepared=store.prepare_adaptive(202001,'tp_main_optuna27',self.policy)
        provisional=self.root/'provisional.csv'
        marketing_list(self.artifact,dict(self.policy,_adaptive_limit=prepared['contact_limit']),provisional)
        first=self.apply()
        self.history(201911,202001,positives=8)
        second=self.apply()
        self.assertEqual(second['status'],'ALREADY_DECIDED')
        self.assertEqual(first['adaptive_decision'],second['adaptive_decision'])
        self.assertEqual(provisional.read_bytes(),(self.root/'adaptive.csv').read_bytes())

    def test_only_latest_three_unique_months(self):
        for m in [201907,201908,201909,201910]: self.history(m,m+2)
        decision=self.apply()['adaptive_decision']
        self.assertEqual(decision['history_months'],[201908,201909,201910])

    def test_incomplete_labels_trigger_explicit_fallback(self):
        self.history(201910,201912)
        with duckdb.connect(str(self.path)) as db:
            db.execute("DELETE FROM core.feedback_labels WHERE feedback_id='labels-201910' AND numero_de_cliente=1")
        r=self.apply()
        self.assertEqual(r['sends'],101)
        self.assertEqual(r['adaptive_decision']['reason'],'INVALID_HISTORY')

    def test_comparison_uses_control_limit(self):
        p=copy.deepcopy(self.policy);p['target_strategy']='tp_main_optuna27'
        alternate=copy.deepcopy(self.summary)
        alternate.update(strategy='modelo_roturas',release_id='comparison-v1',manifest_sha256='c'*64)
        batch=self.store.persist(alternate)['score_batch_id']
        r=CampaignStore(self.path).apply(batch,p,self.root/'comparison.csv')
        self.assertEqual(r['adaptive_decision']['reason'],'NON_TARGET_STRATEGY')
        self.assertEqual(r['sends'],101)


if __name__=='__main__':unittest.main()
