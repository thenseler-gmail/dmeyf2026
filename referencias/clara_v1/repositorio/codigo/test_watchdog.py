import tempfile,sys,time,unittest,json
from pathlib import Path
from operar_prototipo import bounded

class WatchdogTests(unittest.TestCase):
    def test_timeout_kills_worker_and_records_pending_without_publication(self):
        with tempfile.TemporaryDirectory() as d:
            start=time.monotonic()
            with self.assertRaisesRegex(RuntimeError,'MONTH_TIME_LIMIT'):
                bounded([sys.executable,'-c','import time;time.sleep(10)'],d,201909,.2)
            self.assertLess(time.monotonic()-start,5)
            self.assertFalse((Path(d)/'current').exists())
            record=json.loads(next((Path(d)/'attempts').glob('timeout-*.json')).read_text())
            self.assertFalse(record['month_already_committed'])
    def test_timeout_terminates_prediction_descendants(self):
        with tempfile.TemporaryDirectory() as d:
            marker=Path(d)/'orphan_wrote.txt'
            child="import time;from pathlib import Path;time.sleep(1);Path("+repr(str(marker))+").write_text('orphan')"
            parent="import subprocess,sys,time;subprocess.Popen([sys.executable,'-c',"+repr(child)+"]);time.sleep(10)"
            with self.assertRaisesRegex(RuntimeError,'MONTH_TIME_LIMIT'):
                bounded([sys.executable,'-c',parent],d,201909,.3)
            time.sleep(1.2)
            self.assertFalse(marker.exists(),'Un proceso hijo sobrevivió al timeout')
    def test_failure_is_not_reported_as_success(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(RuntimeError,'WORKER_FAILED'):
                bounded([sys.executable,'-c','raise SystemExit(2)'],d,201909,2)

if __name__=='__main__':unittest.main()
