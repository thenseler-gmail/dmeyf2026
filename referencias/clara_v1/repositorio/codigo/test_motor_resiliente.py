import tempfile,unittest,copy
from pathlib import Path
from unittest.mock import patch
import numpy as np
import pandas as pd
import motor_resiliente as motor
from calidad import Checked


def fake_history():
    frame=pd.DataFrame({'numero_de_cliente':range(20),'foto_mes':201908,'m':range(20)})
    report={'month':201908,'issues':[],'scale_factors':{},'status':'NORMAL','population_suspect':False}
    return Checked(frame,frame,report)
def dummy_models():
    return {kind:[{'columns':['x'],'cutoff':201906}] for kind in ['PAQ','BASE_EQ','RED']}
def matrix(frame,month,*args):
    f=frame[frame.foto_mes.eq(month)].sort_values('numero_de_cliente')
    return f.numero_de_cliente.to_numpy(),f[['m']].to_numpy(),['x']
def score(records,x):return (np.arange(len(x))+1)/(len(x)+1)


class MotorTests(unittest.TestCase):
    def test_all_missing_features_cannot_publish_constant_blind_scores(self):
        h=fake_history();h.clean['m']=np.nan
        with self.assertRaisesRegex(ValueError,'NO_OBSERVED_FEATURES'):motor.score(h,[],dummy_models())
    def test_primary_failure_uses_current_backup_and_other_strategy(self):
        h=fake_history()
        with patch.object(motor,'build',matrix),patch.object(motor,'red_features',matrix),patch.object(motor,'predict',score):
            output,info,all_scores=motor.score(h,[],dummy_models(),disable=['PAQ'])
        self.assertEqual(info['strategy'],'RED');self.assertTrue(info['two_strategies_completed'])
        self.assertEqual(output.numero_de_cliente.tolist(),list(range(20)))
        self.assertEqual(output.enviar.sum(),20)
    def test_future_model_is_rejected_per_strategy(self):
        h=fake_history();models=dummy_models();models['PAQ'][0]['cutoff']=201907
        with patch.object(motor,'build',matrix),patch.object(motor,'red_features',matrix),patch.object(motor,'predict',score):
            _,info,_=motor.score(h,[],models)
        self.assertEqual(info['strategy'],'RED');self.assertIn('TEMPORAL',info['errors']['PAQ'])
    def test_scale_rule_does_not_consult_labels(self):
        h=fake_history();h.report['scale_factors']={'m':100}
        with patch.object(motor,'build',matrix),patch.object(motor,'red_features',matrix),patch.object(motor,'predict',score):
            _,info,_=motor.score(h,[],dummy_models(),policy='stress_v1')
        self.assertEqual(info['reason'],'scale_or_history_gap')
    def test_technical_policy_does_not_switch_only_for_distribution_alert(self):
        h=fake_history();h.report['scale_factors']={'m':100}
        with patch.object(motor,'build',matrix),patch.object(motor,'red_features',matrix),patch.object(motor,'predict',score):
            _,info,_=motor.score(h,[],dummy_models(),policy='technical_only')
            _,failed,_=motor.score(h,[],dummy_models(),policy='technical_only',disable=['PAQ'])
        self.assertEqual(info['strategy'],'PAQ');self.assertEqual(failed['strategy'],'RED')
    def test_atomic_publication_idempotency_and_failed_retry(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'operation';root.mkdir()
            for name in ['attempts','generations']:(root/name).mkdir()
            (root/'output').symlink_to('current/output');(root/'reporte.html').symlink_to('current/report.html')
            motor.save(root/'init.json',{'last_month':201907,'quality_code_sha256':motor.sha(motor.HERE/'calidad.py')})
            motor.save(root/'models.json',{})
            source=Path(d)/'201908.csv';fake_history().clean.to_csv(source,index=False)
            output=pd.DataFrame({'numero_de_cliente':range(20),'probabilidad':.5,'enviar':1})
            info={'status':'NORMAL','strategy':'PAQ','reason':'primary_available','rows':20,'contacts':20,'successful_strategies':['PAQ','RED'],'two_strategies_completed':True}
            with patch.object(motor,'load_history',return_value=[]),patch.object(motor,'check',return_value=fake_history()),patch.object(motor,'score',return_value=(output,info,{})):
                receipt=motor.run_month(root,source,201908)
                digest=motor.sha(root/'output/churn_201908.csv')
                again=motor.run_month(root,source,201908)
                self.assertEqual(again['status'],'ALREADY_COMMITTED')
                self.assertEqual(receipt['campaign_sha256'],digest)
                with patch.object(motor,'check',side_effect=ValueError('bad source')):
                    with self.assertRaises(ValueError):motor.run_month(root,source,201909)
                self.assertEqual(motor.read(root/'current/state.json')['last_month'],201908)
                self.assertEqual(motor.sha(root/'output/churn_201908.csv'),digest)
                current=copy.deepcopy(fake_history());current.report['month']=201909
                with patch.object(motor,'check',return_value=current):motor.run_month(root,source,201909)
                self.assertEqual(motor.sha(root/'output/churn_201908.csv'),digest)
                self.assertTrue((root/'output/churn_201909.csv').is_file())
                bad_info={**info,'two_strategies_completed':False}
                with patch.object(motor,'score',return_value=(output,bad_info,{})):
                    with self.assertRaisesRegex(RuntimeError,'FEWER_THAN_TWO'):motor.run_month(root,source,201910)
                self.assertEqual(motor.read(root/'current/state.json')['last_month'],201909)

if __name__=='__main__':unittest.main()
