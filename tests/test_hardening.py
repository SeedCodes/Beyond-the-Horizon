import shutil
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from engine.transaction import Transaction
from engine.recovery import recover
from engine.backup import BackupStore
from engine.planner import InstallPlan, FileOperation
from engine.asset_transaction import install_asset_group
from engine.asset_removal import uninstall_asset_group
from engine.asset_recovery import recover_assets
from engine.asset_journal import AssetJournal


class HardeningTests(unittest.TestCase):

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)

        self.root = Path(temporary.name)
        self.state = self.root / "state"
        self.icons = self.root / "icons"
        self.home = self.root / "home"

        self.home.mkdir()

        self.roots = {"home": self.home}

        source = self.root / "Bibata-Modern-Ice"
        source.mkdir()

        (source / "index.theme").write_text(
            "[Icon Theme]\nName=Bibata\n"
        )

        (source / "icon.svg").write_text("<svg/>")

        self.staged = {
            "Bibata-Modern-Ice": source
        }

    def install(self):
        return install_asset_group(
            "bibata", self.staged,
            self.state, self.icons
        )

    def interrupt_install(self):
        with patch(
            "engine.asset_transaction.rename_noreplace",
            side_effect=RuntimeError("Interrupted"),
        ):
            with self.assertRaisesRegex(
                RuntimeError, "Interrupted"
            ):
                self.install()

    def test_asset_journal_blocks_file_transaction(self):
        self.interrupt_install()

        with self.assertRaisesRegex(
            RuntimeError, "Unfinished asset"
        ):
            with Transaction(self.state, self.roots):
                pass

    def test_asset_journal_blocks_file_recovery(self):
        self.interrupt_install()

        with self.assertRaisesRegex(
            RuntimeError, "Unfinished asset"
        ):
            recover(self.state, self.roots)

    def test_replaced_staging_rejected(self):
        self.interrupt_install()

        workspace = self.icons / ".bth-asset-pending"
        original = self.icons / "original-workspace"

        workspace.rename(original)

        shutil.copytree(
            original, workspace, symlinks=True
        )

        with self.assertRaisesRegex(
            RuntimeError, "identity changed"
        ):
            recover_assets(self.state, self.icons)

        self.assertTrue(workspace.exists())
        self.assertTrue(original.exists())

    def test_identical_replacement_asset_rejected(self):
        self.interrupt_install()

        workspace = self.icons / ".bth-asset-pending"
        theme = workspace / "Bibata-Modern-Ice"
        original = self.root / "original-theme"

        theme.rename(original)

        shutil.copytree(
            original, theme, symlinks=True
        )

        with self.assertRaisesRegex(
            RuntimeError, "identity changed"
        ):
            recover_assets(self.state, self.icons)

        self.assertFalse(
            (self.icons / "Bibata-Modern-Ice").exists()
        )

    def test_replaced_quarantine_preserved(self):
        self.install()

        with patch(
            "engine.asset_removal.shutil.rmtree",
            side_effect=RuntimeError("Interrupted"),
        ):
            with self.assertRaisesRegex(
                RuntimeError, "Interrupted"
            ):
                uninstall_asset_group(
                    "bibata", self.state, self.icons
                )

        workspace = self.icons / ".bth-asset-pending"

        workspace.rename(
            self.icons / "original-quarantine"
        )

        workspace.mkdir()

        personal = workspace / "personal.txt"
        personal.write_text("preserve")

        with self.assertRaisesRegex(
            RuntimeError, "identity changed"
        ):
            recover_assets(self.state, self.icons)

        self.assertEqual(
            personal.read_text(), "preserve"
        )

    def test_backup_root_change_rejected(self):
        target = self.home / "config.txt"
        target.write_text("original")

        store = BackupStore(self.state, self.roots)

        store.apply(
            "home", "config.txt", b"installed"
        )

        other = self.root / "other"
        other.mkdir()

        reopened = BackupStore(
            self.state, {"home": other}
        )

        with self.assertRaisesRegex(
            ValueError, "destination mismatch"
        ):
            reopened.restore_all()

        self.assertEqual(
            target.read_text(), "installed"
        )

    def test_invalid_backup_digest_rejected(self):
        target = self.home / "config.txt"
        target.write_text("original")

        store = BackupStore(self.state, self.roots)

        record = store.capture(
            "home", "config.txt"
        )

        record["sha256"] = "../outside"

        with self.assertRaisesRegex(
            ValueError, "Invalid backup checksum"
        ):
            store.restore_all()

    def test_overlapping_destinations_rejected(self):
        plan = InstallPlan()

        plan.add(FileOperation(
            "test", "home", "parent", b"one"
        ))

        plan.add(FileOperation(
            "test", "home", "parent/child", b"two"
        ))

        with self.assertRaisesRegex(
            ValueError, "Overlapping destination"
        ):
            plan.execute(self.state, self.roots)

        self.assertFalse(
            (self.home / "parent").exists()
        )

    def test_journal_identity_schema(self):
        self.interrupt_install()

        journal = AssetJournal(
            self.state, self.icons
        )

        record = journal.load()

        self.assertEqual(record["version"], 2)

        self.assertEqual(
            set(record["identities"]),
            {"workspace", "Bibata-Modern-Ice"}
        )


if __name__ == "__main__":
    unittest.main()
