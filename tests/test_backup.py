import tempfile
import unittest
from pathlib import Path

from engine.backup import BackupStore


class BackupTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.config = self.root / "config"
        self.config.mkdir()

        self.state = self.root / "state"
        self.roots = {"config": self.config}

        self.store = BackupStore(self.state, self.roots)

    def test_original_restoration(self):
        target = self.config / "settings"
        target.write_bytes(b"original")

        self.store.apply("config", "settings", b"custom")
        self.assertEqual(target.read_bytes(), b"custom")

        self.store.restore_all()
        self.assertEqual(target.read_bytes(), b"original")

    def test_new_file_removal(self):
        target = self.config / "new-file"

        self.store.apply("config", "new-file", b"created")
        self.assertTrue(target.exists())

        self.store.restore_all()
        self.assertFalse(target.exists())

    def test_reinstall_preserves_original(self):
        target = self.config / "settings"
        target.write_bytes(b"original")

        self.store.apply("config", "settings", b"version1")
        self.store.apply("config", "settings", b"version2")

        self.store.restore_all()
        self.assertEqual(target.read_bytes(), b"original")

    def test_manifest_persistence(self):
        target = self.config / "settings"
        target.write_bytes(b"original")

        self.store.apply("config", "settings", b"custom")

        reopened = BackupStore(self.state, self.roots)
        reopened.restore_all()

        self.assertEqual(target.read_bytes(), b"original")

    def test_permission_restoration(self):
        target = self.config / "settings"
        target.write_bytes(b"original")
        target.chmod(0o640)

        self.store.apply(
            "config", "settings", b"custom", mode=0o644
        )

        self.store.restore_all()
        self.assertEqual(target.stat().st_mode & 0o777, 0o640)

    def test_corrupted_backup_rejected(self):
        target = self.config / "settings"
        target.write_bytes(b"original")

        self.store.apply("config", "settings", b"custom")

        for obj in self.store.objects.iterdir():
            obj.write_bytes(b"corrupted")

        with self.assertRaises(ValueError):
            self.store.restore_all()

        self.assertEqual(target.read_bytes(), b"custom")

    def test_path_traversal_rejected(self):
        with self.assertRaises(ValueError):
            self.store.apply("config", "../outside", b"unsafe")

    def test_absolute_path_rejected(self):
        with self.assertRaises(ValueError):
            self.store.apply("config", "/tmp/outside", b"unsafe")

    def test_symbolic_link_rejected(self):
        original = self.root / "original"
        original.write_bytes(b"protected")

        link = self.config / "link"
        link.symlink_to(original)

        with self.assertRaises(ValueError):
            self.store.apply("config", "link", b"unsafe")

        self.assertEqual(original.read_bytes(), b"protected")

    def test_unrelated_files_preserved(self):
        unrelated = self.config / "unrelated"
        unrelated.write_bytes(b"untouched")

        self.store.apply("config", "managed", b"custom")
        self.store.restore_all()

        self.assertEqual(unrelated.read_bytes(), b"untouched")


if __name__ == "__main__":
    unittest.main()
