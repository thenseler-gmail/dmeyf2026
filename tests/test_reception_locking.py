from pathlib import Path
import tempfile
import unittest

from churn_pipeline.reception.domain import Busy
from churn_pipeline.reception.locking import FileLock


class LockTests(unittest.TestCase):
    def test_second_lock_is_rejected_and_first_is_released(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "operation.lock"
            with FileLock(path).hold():
                with self.assertRaises(Busy):
                    with FileLock(path).hold():
                        self.fail("Se adquirió dos veces el bloqueo")
            with FileLock(path).hold():
                pass

    def test_exception_releases_lock(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "operation.lock"
            with self.assertRaisesRegex(RuntimeError, "downstream"):
                with FileLock(path).hold():
                    raise RuntimeError("downstream")
            with FileLock(path).hold():
                pass
