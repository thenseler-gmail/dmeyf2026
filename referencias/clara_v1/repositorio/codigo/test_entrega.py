import unittest,tempfile,json
from pathlib import Path
from unittest.mock import patch
import pandas as pd
from calidad import check
import motor_resiliente as motor
from test_calidad import frame,SPEC
from test_motor_resiliente import fake_history

class ReleaseTests(unittest.TestCase):
 def test_detector_cannot_distinguish_real_zero_shift(self):
  old=check(frame(201901),201901,SPEC)
  new=frame(201902);new['mcomisiones']=0
  result=check(new,201902,SPEC,[old])
  self.assertEqual(result.report['marked_columns']['mcomisiones'],'MASS_ZERO')
  # The same observations can represent an outage OR a real business change.
  self.assertTrue(result.clean.mcomisiones.isna().all())
 def test_calendar_history_window_uses_requested_month(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);(root/'history').mkdir();(root/'current').mkdir()
   motor.save(root/'init.json',{})
   motor.save(root/'current/state.json',{'months':{'202001':{'generation':'x'}}})
   motor.save(root/'history/201904.json',{'month':201904})
   # For June, April is too old; January must be read exactly once.
   motor.save(root/'generations/x/quality.json',{'month':202001})
   with patch.object(motor,'parquet_read',return_value=fake_history().clean) as reader:
    hist=motor.load_history(root,202006)
   self.assertEqual([h.report['month'] for h in hist],[202001]);self.assertEqual(reader.call_count,1)
 def test_changed_metadata_cannot_republish_same_input(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);(root/'attempts').mkdir();(root/'current').mkdir()
   source=root/'202001.csv';source.write_text('a\n1\n')
   motor.save(root/'current/state.json',{'last_month':202001,'months':{'202001':{'input_sha256':motor.sha(source),'metadata_sha256':'different'}}})
   with self.assertRaisesRegex(ValueError,'DIFFERENT_METADATA'):motor.run_month(root,source,202001)
 def test_initial_history_corruption_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);motor.save(root/'history/201912.json',{'month':201912})
   path=root/'history/201912.parquet';path.write_bytes(b'changed')
   motor.save(root/'init.json',{'history_hashes':{'history/201912.parquet':'expected'}})
   with self.assertRaisesRegex(ValueError,'HISTORY_CHANGED'):motor.load_history(root,202001)
if __name__=='__main__':unittest.main()

class PredictionIsolationTests(unittest.TestCase):
 def test_strategy_timeout_becomes_recoverable_error(self):
  import runtime,subprocess,numpy as np
  with patch('subprocess.run',side_effect=subprocess.TimeoutExpired('worker',180)):
   with self.assertRaisesRegex(RuntimeError,'STRATEGY_TIMEOUT'):runtime.predict([],np.zeros((2,1)))
 def test_worker_failure_is_not_silently_accepted(self):
  import runtime,subprocess,numpy as np
  with patch('subprocess.run',return_value=subprocess.CompletedProcess([],1,'','MODEL_HASH_MISMATCH')):
   with self.assertRaisesRegex(RuntimeError,'MODEL_HASH_MISMATCH'):runtime.predict([],np.zeros((2,1)))

class MetadataTests(unittest.TestCase):
 def test_unknown_source_does_not_certify_freshness(self):
  with self.assertRaisesRegex(ValueError,'UNKNOWN_SOURCE'):check(frame(201901),201901,SPEC,metadata={'source_months':{'inventada':201901}})
 def test_one_current_source_does_not_certify_all(self):
  result=check(frame(201901),201901,SPEC,metadata={'source_months':{'rentabilidad_comisiones':201901}})
  self.assertEqual(result.report['source_freshness'],'partial_or_stale_metadata')
 def test_invalid_source_month_is_rejected(self):
  with self.assertRaisesRegex(ValueError,'INVALID_SOURCE_MONTH'):check(frame(201901),201901,SPEC,metadata={'source_months':{'rentabilidad_comisiones':201813}})

class ConstantScoresTests(unittest.TestCase):
 def test_constant_predictions_cannot_be_campaign(self):
  from test_motor_resiliente import dummy_models,matrix
  import numpy as np
  h=fake_history()
  with patch.object(motor,'build',matrix),patch.object(motor,'red_features',matrix),patch.object(motor,'predict',return_value=np.full(20,.5)):
   with self.assertRaisesRegex(RuntimeError,'NO_VALID_STRATEGY'):motor.score(h,[],dummy_models(),policy='technical_only')
