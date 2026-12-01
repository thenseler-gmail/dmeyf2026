import csv,json,unittest
from copy import deepcopy
from pathlib import Path
import test_score_store as fixtures
from churn_pipeline.campaign import CampaignStore,load_policy
from churn_pipeline.evaluation import evaluate,register_delivery,validate_source,future_month


class EvaluationTests(unittest.TestCase):
    setUp=fixtures.ScoreStoreTests.setUp
    query=fixtures.ScoreStoreTests.query
    write=fixtures.ScoreStoreTests.write
    def campaign(self,k=1):
        score=self.store.persist(self.summary)
        policy=load_policy(Path(__file__).resolve().parents[1]/'config/send_main_legacy_trial.json')
        campaign=CampaignStore(self.path).apply(score['score_batch_id'],dict(policy,contact_limit=k),self.root/'campaign.csv')
        register_delivery(self.path,[campaign],'main')
        return campaign
    def labels(self,values):
        file=self.root/'labels.csv'
        with file.open('w',newline='') as f:
            w=csv.writer(f);w.writerow(['numero_de_cliente','clase_ternaria']);w.writerows(values)
        return file
    def source(self):
        return dict(month=202001,label_as_of=202003,for_evaluation_only=True,
                    source_type='OBSERVED_COMPLETE_SNAPSHOTS',source_months=[202001,202002,202003],
                    monthly_counts=[[202001,2,2],[202002,2,2],[202003,1,1]])
    def economics(self):
        return json.loads((Path(__file__).resolve().parents[1]/'config/evaluation_main.json').read_text())
    def test_gain_auc_and_idempotent_evaluation(self):
        self.campaign()
        labels=self.labels([(1,'CONTINUA'),(9000000000000,'BAJA+2')])
        first=evaluate(self.path,labels,self.source(),self.economics())
        evaluate(self.path,labels,self.source(),self.economics())
        row=first['results'][0]
        self.assertEqual(row['auc'],1.0);self.assertEqual(row['month_gain'],1072500)
        self.assertEqual(self.query('SELECT count(*) FROM core.campaign_evaluations'),[(1,)])
    def test_ties_have_auc_half_and_baja1_is_not_business_positive(self):
        self.write([(1,0.5),(9000000000000,0.5)])
        self.campaign()
        result=evaluate(self.path,self.labels([(1,'BAJA+1'),(9000000000000,'BAJA+2')]),self.source(),self.economics())
        self.assertEqual(result['results'][0]['auc'],0.5)
        self.assertEqual(result['results'][0]['month_gain'],-27500)
    def test_single_class_auc_is_undefined(self):
        self.campaign()
        result=evaluate(self.path,self.labels([(1,'CONTINUA'),(9000000000000,'BAJA+1')]),self.source(),self.economics())
        self.assertIsNone(result['results'][0]['auc'])
    def test_partial_or_invalid_feedback_rolls_back(self):
        self.campaign()
        for values in ([(1,'BAJA+2')],[(1,'X'),(9000000000000,'CONTINUA')],[(1,'BAJA+2'),(1,'CONTINUA')]):
            with self.assertRaises(ValueError): evaluate(self.path,self.labels(values),self.source(),self.economics())
        self.assertEqual(self.query('SELECT count(*) FROM core.feedback_batches'),[(0,)])
    def test_maturity_and_delivery_immutability(self):
        campaign=self.campaign()
        source=self.source();source['label_as_of']=202002
        with self.assertRaises(ValueError): validate_source(source)
        self.assertEqual(future_month(201911),202001)
        register_delivery(self.path,[campaign],'main')
        bad=deepcopy(campaign);bad['strategy']='other'
        with self.assertRaises(ValueError): register_delivery(self.path,[bad],'other')

if __name__=='__main__': unittest.main()
