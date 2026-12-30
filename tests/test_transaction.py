import tempfile
import unittest
from pathlib import Path

from engine.backup import BackupStore
from engine.transaction import Transaction


class TransactionTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.config = self.root / "config"
        self.config.mkdir()
        self.state = self.root / "state"
        self.roots = {"config": self.config}

    def transaction(self):
        return Transaction(self.state, self.roots)

    def test_successful_installation(self):
        with self.transaction() as tx:
            tx.apply("config", "settings", b"custom")

        self.assertEqual(
            (self.config / "settings").read_bytes(),
            b"custom"
        )
        self.assertFalse((self.state / "pending").exists())

    def test_failed_first_installation(self):
        target = self.config / "settings"
        target.write_bytes(b"original")

        with self.assertRaises(RuntimeError):
            with self.transaction() as tx:
                tx.apply("config", "settings", b"custom")
                tx.apply("config", "new-file", b"new")
                raise RuntimeError("Simulated failure")

        self.assertEqual(target.read_bytes(), b"original")
        self.assertFalse((self.config / "new-file").exists())
        self.assertFalse((self.state / "manifest.json").exists())

    def test_failed_reinstallation(self):
        target = self.config / "settings"
        target.write_bytes(b"original")

        with self.transaction() as tx:
            tx.apply("config", "settings", b"version1")

        with self.assertRaises(RuntimeError):
            with self.transaction() as tx:
                tx.apply("config", "settings", b"version2")
                raise RuntimeError("Update failed")

        self.assertEqual(target.read_bytes(), b"version1")

        BackupStore(self.state, self.roots).restore_all()
        self.assertEqual(target.read_bytes(), b"original")

    def test_unfinished_transaction_rejected(self):
        (self.state / "pending").mkdir(parents=True)

        with self.assertRaises(RuntimeError):
            with self.transaction():
                pass


if __name__ == "__main__":
    unittest.main()
