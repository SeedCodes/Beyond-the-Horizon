import tempfile
import unittest
from pathlib import Path

from engine.backup import BackupStore
from engine.recovery import recover
from engine.transaction import Transaction


class RecoveryTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.config = self.root / "config"
        self.config.mkdir()
        self.state = self.root / "state"
        self.roots = {"config": self.config}

    def interrupt(self, data):
        tx = Transaction(self.state, self.roots)
        tx.__enter__()

        try:
            tx.apply("config", "settings", data)
            tx.apply("config", "temporary", b"new")
        finally:
            # Simulate termination without transaction cleanup.
            tx.lock.__exit__(None, None, None)

    def test_recover_interrupted_installation(self):
        target = self.config / "settings"
        target.write_bytes(b"original")

        self.interrupt(b"custom")

        self.assertEqual(
            recover(self.state, self.roots), 2
        )

        self.assertEqual(target.read_bytes(), b"original")
        self.assertFalse(
            (self.config / "temporary").exists()
        )
        self.assertFalse(
            (self.state / "manifest.json").exists()
        )

    def test_recover_interrupted_update(self):
        target = self.config / "settings"
        target.write_bytes(b"original")

        with Transaction(self.state, self.roots) as tx:
            tx.apply("config", "settings", b"version1")

        self.interrupt(b"version2")
        recover(self.state, self.roots)

        self.assertEqual(target.read_bytes(), b"version1")

        BackupStore(
            self.state, self.roots
        ).restore_all()

        self.assertEqual(target.read_bytes(), b"original")

    def test_recovery_without_pending_transaction(self):
        self.assertEqual(
            recover(self.state, self.roots), 0
        )

    def test_recovery_is_repeatable(self):
        self.interrupt(b"custom")
        recover(self.state, self.roots)

        self.assertEqual(
            recover(self.state, self.roots), 0
        )

    def test_empty_pending_preserves_manifest(self):
        with Transaction(self.state, self.roots) as tx:
            tx.apply("config", "settings", b"custom")

        manifest = self.state / "manifest.json"
        before = manifest.read_bytes()

        (self.state / "pending").mkdir()

        recover(self.state, self.roots)

        self.assertEqual(manifest.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
