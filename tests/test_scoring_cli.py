from contextlib import nullcontext, redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from churn_pipeline.cli import main
from churn_pipeline.quality import SCORE_NODE, PERSIST_NODE


class ScoringCLITests(unittest.TestCase):
    def setUp(self):
        self.out,self.err=io.StringIO(),io.StringIO()
        self.plan=patch('churn_pipeline.cli.load_plan').start()
        self.plan.return_value.sha256='plan'
        self.lock=patch('churn_pipeline.cli.FileLock').start()
        self.lock.return_value.hold.side_effect=lambda:nullcontext()
        self.quality=patch('churn_pipeline.cli.QualityStore').start()
        self.predictor=patch('churn_pipeline.cli.NativeEnsemble').start()
        self.predictor.return_value.manifest={'release_id':'test-v1'}
        self.predictor.return_value.manifest_sha256='a'*64
        self.score=patch('churn_pipeline.cli.score_month').start()
        self.score.return_value={'month':202001,'campaign_generated':False}
        self.store=patch('churn_pipeline.cli.ScoreStore').start()
        self.store.return_value.persist.return_value=dict(status='STORED',month=202001,rows=2)
        self.writer=patch('churn_pipeline.cli.write_report').start()
        self.receive=patch('churn_pipeline.cli.build_reception').start()
        self.addCleanup(patch.stopall)

    def invoke(self,*options):
        with redirect_stdout(self.out),redirect_stderr(self.err):
            return main(['puntuar','202001','--root','runtime','--release','release',
                         '--plan','plan.json',*options])

    def test_explicit_release_and_limits_reach_scorer_without_reingestion(self):
        self.assertEqual(self.invoke('--batch-size','7','--threads','2'),0)
        self.receive.assert_not_called()
        self.assertEqual(self.predictor.call_args.kwargs,{'threads':2})
        self.assertEqual(self.score.call_args.kwargs,{'batch_size':7})
        output=self.score.call_args.args[4]
        self.assertTrue(output.is_relative_to(Path('runtime').resolve()/'artifacts/scores/test-v1/202001'))
        self.assertEqual([call.kwargs['node'] for call in self.quality.return_value.record.call_args_list], [SCORE_NODE,PERSIST_NODE])
        self.assertFalse(json.loads(self.out.getvalue())['campaign_generated'])

    def test_bad_release_is_recorded_as_sanitized_error(self):
        self.predictor.side_effect=ValueError('potentially private detail')
        self.assertEqual(self.invoke(),1)
        self.score.assert_not_called()
        report=self.writer.call_args.args[1]
        self.assertEqual(report['status'],'ERROR')
        self.assertIsNone(report['output'])
        self.assertNotIn('potentially private detail',json.dumps(report))
        self.assertEqual(self.quality.return_value.record.call_args.kwargs['node'],SCORE_NODE)

    def test_persistence_failure_is_observable_and_does_not_claim_success(self):
        self.store.return_value.persist.side_effect=ValueError('storage failure')
        self.assertEqual(self.invoke(),1)
        report=self.writer.call_args.args[1]
        self.assertEqual(report['status'],'ERROR')
        self.assertEqual(self.quality.return_value.record.call_args.kwargs['node'],PERSIST_NODE)

    def test_runtime_failure_is_recorded_without_success(self):
        self.score.side_effect=ValueError('invalid score')
        self.assertEqual(self.invoke(),1)
        self.assertEqual(self.quality.return_value.record.call_count,1)
        self.assertEqual(self.writer.call_args.args[1]['error_type'],'ValueError')


if __name__=='__main__': unittest.main()
