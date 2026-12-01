import json
from pathlib import Path
import unittest

import test_score_store as fixtures
from churn_pipeline.campaign import CampaignStore,load_policy,policy_hash,validate_policy


class CampaignTests(unittest.TestCase):
    setUp=fixtures.ScoreStoreTests.setUp
    write=fixtures.ScoreStoreTests.write
    query=fixtures.ScoreStoreTests.query

    def policy(self,k=1):
        p=load_policy(Path(__file__).resolve().parents[1]/'config/send_main_legacy_trial.json')
        return dict(p,contact_limit=k)

    def apply(self,policy=None):
        batch=self.store.persist(self.summary)
        return CampaignStore(self.path).apply(batch['score_batch_id'],policy or self.policy(),self.root/'campaign.csv')

    def test_selects_highest_score_and_exports_all_clients(self):
        result=self.apply()
        self.assertEqual(result['sends'],1)
        self.assertEqual(self.query('SELECT numero_de_cliente,enviar FROM core.campaign_decisions ORDER BY numero_de_cliente'),[(1,0),(9000000000000,1)])
        self.assertEqual((self.root/'campaign.csv').read_text().splitlines()[0],'numero_de_cliente,probabilidad,enviar')
        self.assertFalse(result['production_approved'])

    def test_equal_scores_use_ascending_client_id(self):
        self.write([(1,0.5),(9000000000000,0.5)])
        self.apply()
        self.assertEqual(self.query('SELECT numero_de_cliente FROM core.campaign_decisions WHERE enviar=1'),[(1,)])

    def test_replay_is_idempotent_and_can_reexport(self):
        first=self.apply(); (self.root/'campaign.csv').unlink()
        second=self.apply()
        self.assertEqual(second['status'],'ALREADY_DECIDED')
        self.assertEqual(first['output_sha256'],second['output_sha256'])
        self.assertEqual(self.query('SELECT count(*) FROM core.campaign_decisions'),[(2,)])

    def test_small_population_never_fabricates_clients(self):
        result=self.apply(self.policy(4500))
        self.assertEqual((result['rows'],result['sends']),(2,2))

    def test_new_policy_keeps_previous_decisions(self):
        self.apply(); self.apply(self.policy(2))
        self.assertEqual(self.query('SELECT count(*) FROM core.campaign_batches'),[(2,)])

    def test_invalid_and_unimplemented_policies_fail(self):
        for change in ({'contact_limit':0},{'contact_limit':True},{'kind':'expected_gain'}, {'status':'PRODUCTION'}):
            with self.assertRaises(ValueError): validate_policy(dict(self.policy(),**change))
        self.assertNotEqual(policy_hash(self.policy()),policy_hash(self.policy(2)))


if __name__=='__main__': unittest.main()
