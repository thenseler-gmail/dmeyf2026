"""Real synthetic CSV → scoring → adaptive campaign → publication → replay."""
import csv
import json
from pathlib import Path
import tempfile
import unittest

import duckdb
import test_workflow as fixtures
from churn_pipeline.workflow import process_month,verify_publication


class AdaptiveWorkflowTests(unittest.TestCase):
    command=fixtures.WorkflowTests.command
    model=fixtures.WorkflowTests.model

    def test_adaptive_policy_publishes_and_replays_without_redeciding(self):
        project=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);plan=project/'config/features_b0.json';schema=project/'config/validation.json'
            policy=project/'config/send_main_adaptive_trial.json'
            cfg=dict(mode='END_TO_END_TRIAL',official_strategy='tp_main_optuna27',schema=str(schema),
                     policy=str(policy),economics=str(project/'config/evaluation_main.json'),
                     parallel=False,worker_threads=1,timeout_seconds=900,strategies=[])
            for sid,comparison in [('tp_main_optuna27',False),('modelo_roturas',True)]:
                cfg['strategies'].append(dict(id=sid,comparison_only=comparison,plan=str(plan),
                    release=self.model(root,plan,sid,comparison)))
            config=root/'workflow.json';config.write_text(json.dumps(cfg))
            self.command(['inicializar-bd','--root',str(root)])
            data=json.loads((project/'tests/fixtures/features_b0_golden.json').read_text(encoding='utf-8'))
            inbox=root/'inbox';inbox.mkdir()
            for month in [201911,201912,202001]:
                rows=[r for r in data['input_rows'] if r['foto_mes']==month]
                file=inbox/f'{month}.csv'
                with file.open('w',newline='') as f:
                    writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
                if month<202001:
                    self.command(['cargar',str(file),'--root',str(root),'--engine','duckdb','--schema',str(schema)])
            result=process_month(file,root,config)
            self.assertEqual(result['status'],'TRIAL_COMPLETED')
            main=next(c for c in result['campaigns'] if c['strategy']=='tp_main_optuna27')
            self.assertEqual(main['adaptive_decision']['history_months'],[201908,201909,201910])
            self.assertEqual(main['sends'],0) # floor(3% of the three-client synthetic population)
            verify_publication(result['receipt_path'])
            output=(root/'output/churn_202001.csv').read_bytes()
            replay=process_month(file,root,config)
            self.assertEqual(replay['status'],'ALREADY_PUBLISHED')
            self.assertEqual(output,(root/'output/churn_202001.csv').read_bytes())
            with duckdb.connect(str(root/'state/churn.duckdb'),read_only=True) as db:
                self.assertEqual(db.execute('SELECT count(*) FROM core.send_policy_resolutions').fetchone()[0],2)


if __name__=='__main__':unittest.main()
