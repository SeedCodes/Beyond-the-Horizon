import tempfile
import unittest
from pathlib import Path

from engine.backup import BackupStore
from engine.transaction import Transaction
from engine.conflicts import (
    detect_conflicts,
    require_clean,
    ConfigurationConflict,
)


class ConflictTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.config = self.root / "config"
        self.config.mkdir()
        self.state = self.root / "state"
        self.roots = {"config": self.config}
        self.target = self.config / "settings"

        with Transaction(self.state, self.roots) as tx:
            tx.apply("config", "settings", b"installed")

    def store(self):
        return BackupStore(self.state, self.roots)

    def test_unchanged_file(self):
        self.assertEqual(detect_conflicts(self.store()), [])

    def test_modified_file(self):
        self.target.write_bytes(b"user changes")

        self.assertEqual(
            detect_conflicts(self.store()), [self.target]
        )

    def test_deleted_file(self):
        self.target.unlink()

        self.assertEqual(
            detect_conflicts(self.store()), [self.target]
        )

    def test_permission_change(self):
        self.target.chmod(0o600)

        self.assertEqual(
            detect_conflicts(self.store()), [self.target]
        )

    def test_conflict_guard(self):
        self.target.write_bytes(b"user changes")

        with self.assertRaises(ConfigurationConflict):
            require_clean(self.store())

        self.assertEqual(
            self.target.read_bytes(), b"user changes"
        )


if __name__ == "__main__":
    unittest.main()
