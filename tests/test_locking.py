import tempfile
import unittest
from pathlib import Path

from engine.locking import operation_lock, OperationBusy


class LockingTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.state = Path(self.temp.name) / "state"

    def test_lock_acquisition(self):
        with operation_lock(self.state):
            self.assertTrue(
                (self.state / "operation.lock").exists()
            )

    def test_concurrent_operation_rejected(self):
        with operation_lock(self.state):
            with self.assertRaises(OperationBusy):
                with operation_lock(self.state):
                    pass

    def test_lock_released_after_completion(self):
        with operation_lock(self.state):
            pass

        with operation_lock(self.state):
            pass

    def test_lock_released_after_exception(self):
        with self.assertRaises(RuntimeError):
            with operation_lock(self.state):
                raise RuntimeError("Simulated failure")

        with operation_lock(self.state):
            pass


if __name__ == "__main__":
    unittest.main()
