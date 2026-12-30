import tempfile
import unittest
from pathlib import Path

from engine.backup import BackupStore
from engine.transaction import Transaction
from engine.conflicts import ConfigurationConflict


class ProtectionTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.config = self.root / "config"
        self.config.mkdir()

        self.state = self.root / "state"
        self.roots = {"config": self.config}

        self.target = self.config / "settings"
        self.target.write_bytes(b"original")

        with self.transaction() as tx:
            tx.apply("config", "settings", b"installed")

        self.target.write_bytes(b"user changes")

    def transaction(self, force=False):
        return Transaction(
            self.state, self.roots, force=force
        )

    def test_modified_installation_refused(self):
        with self.assertRaises(ConfigurationConflict):
            with self.transaction():
                pass

        self.assertEqual(
            self.target.read_bytes(), b"user changes"
        )

        self.assertFalse(
            (self.state / "pending").exists()
        )

    def test_explicit_force_allowed(self):
        with self.transaction(force=True) as tx:
            tx.apply("config", "settings", b"updated")

        self.assertEqual(
            self.target.read_bytes(), b"updated"
        )

    def test_force_preserves_original_backup(self):
        with self.transaction(force=True) as tx:
            tx.apply("config", "settings", b"updated")

        BackupStore(
            self.state, self.roots
        ).restore_all()

        self.assertEqual(
            self.target.read_bytes(), b"original"
        )

    def test_failed_force_preserves_user_changes(self):
        with self.assertRaises(RuntimeError):
            with self.transaction(force=True) as tx:
                tx.apply("config", "settings", b"updated")
                raise RuntimeError("Simulated failure")

        self.assertEqual(
            self.target.read_bytes(), b"user changes"
        )


if __name__ == "__main__":
    unittest.main()
