import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.backup import BackupStore
from engine.transaction import Transaction
from engine.restore import uninstall
from engine.conflicts import ConfigurationConflict


class RestoreTests(unittest.TestCase):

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

        with Transaction(self.state, self.roots) as tx:
            tx.apply("config", "settings", b"installed")
            tx.apply("config", "new-file", b"created")

    def uninstall(self, force=False):
        return uninstall(
            self.state, self.roots, force=force
        )

    def test_complete_uninstallation(self):
        self.assertEqual(self.uninstall(), 2)
        self.assertEqual(
            self.target.read_bytes(), b"original"
        )
        self.assertFalse(
            (self.config / "new-file").exists()
        )

    def test_manifest_retired(self):
        self.uninstall()

        self.assertFalse(
            (self.state / "manifest.json").exists()
        )

    def test_repeated_uninstallation(self):
        self.uninstall()
        self.assertEqual(self.uninstall(), 0)

    def test_modified_file_protected(self):
        self.target.write_bytes(b"user changes")

        with self.assertRaises(ConfigurationConflict):
            self.uninstall()

        self.assertEqual(
            self.target.read_bytes(), b"user changes"
        )

    def test_fresh_backup_after_reinstall(self):
        self.uninstall()
        self.target.write_bytes(b"new original")

        with Transaction(self.state, self.roots) as tx:
            tx.apply("config", "settings", b"installed")

        self.uninstall()

        self.assertEqual(
            self.target.read_bytes(), b"new original"
        )

    def test_failed_uninstallation_rolls_back(self):
        original_restore = BackupStore.restore_all

        def simulated_failure(store):
            if store.state == self.state:
                self.target.write_bytes(b"partial restore")
                raise RuntimeError("Simulated failure")

            return original_restore(store)

        with patch.object(
            BackupStore, "restore_all", simulated_failure
        ):
            with self.assertRaises(RuntimeError):
                self.uninstall()

        self.assertEqual(
            self.target.read_bytes(), b"installed"
        )
        self.assertTrue(
            (self.state / "manifest.json").exists()
        )


if __name__ == "__main__":
    unittest.main()
