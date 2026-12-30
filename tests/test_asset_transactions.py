import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.asset_transaction import install_asset_group
from engine.asset_removal import uninstall_asset_group
from engine.asset_recovery import recover_assets
from engine.asset_manifest import AssetManifest
from engine.asset_journal import AssetJournal
from engine.asset_ownership import ASSET_GROUPS
from engine.filesystem import rename_noreplace
from engine.locking import operation_lock, OperationBusy


class AssetTransactionTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.state = self.root / "state"
        self.icons = self.root / "icons"
        self.source = self.root / "source"

        self.source.mkdir()

        self.manifest = AssetManifest(
            self.state, self.icons
        )

        self.journal = AssetJournal(
            self.state, self.icons
        )

        self.staged = {}

        for names in ASSET_GROUPS.values():
            for name in names:
                theme = self.source / name
                theme.mkdir()

                (theme / "index.theme").write_text(
                    f"[Icon Theme]\nName={name}\n"
                )

                (theme / "icon.svg").write_text("<svg/>")

                (theme / "alias.svg").symlink_to(
                    "icon.svg"
                )

                self.staged[name] = theme

        (
            self.source / "Colloid-Nord-Dark/shared.svg"
        ).symlink_to(
            "../Colloid-Nord-Light/icon.svg"
        )

    def install(self, group):
        return install_asset_group(
            group, self.staged,
            self.state, self.icons
        )

    def remove(self, group):
        return uninstall_asset_group(
            group, self.state, self.icons
        )

    def recover(self):
        return recover_assets(
            self.state, self.icons
        )

    def interrupt_after_one(self, module, operation):
        moved = []

        def interrupted(src, dst):
            if moved:
                raise RuntimeError("Simulated interruption")

            rename_noreplace(src, dst)
            moved.append(dst)

        with patch(
            module + ".rename_noreplace",
            side_effect=interrupted,
        ):
            with self.assertRaisesRegex(
                RuntimeError, "Simulated interruption"
            ):
                operation()

        self.assertEqual(len(moved), 1)

    # ===== DEPLOYMENT =====

    def test_install_colloid(self):
        self.assertEqual(
            self.install("colloid"), "installed"
        )
        self.assertEqual(len(self.manifest.load()), 3)

    def test_install_bibata(self):
        self.assertEqual(
            self.install("bibata"), "installed"
        )
        self.assertEqual(len(self.manifest.load()), 1)

    def test_install_all_assets(self):
        self.install("colloid")
        self.install("bibata")

        self.assertEqual(len(self.manifest.load()), 4)

    def test_reinstallation(self):
        self.install("colloid")

        before = self.manifest.path.read_bytes()

        self.assertEqual(
            self.install("colloid"), "reuse-managed"
        )

        self.assertEqual(
            before, self.manifest.path.read_bytes()
        )

    def test_symbolic_links_preserved(self):
        self.install("colloid")

        alias = (
            self.icons / "Colloid-Nord-Dark/shared.svg"
        )

        self.assertTrue(alias.is_symlink())
        self.assertEqual(alias.read_text(), "<svg/>")

    def test_unmanaged_assets_not_claimed(self):
        self.icons.mkdir()

        import shutil

        shutil.copytree(
            self.staged["Bibata-Modern-Ice"],
            self.icons / "Bibata-Modern-Ice",
            symlinks=True,
        )

        self.assertEqual(
            self.install("bibata"), "reuse-unmanaged"
        )

        self.assertEqual(self.manifest.load(), {})

    def test_successful_install_cleanup(self):
        self.install("bibata")

        self.assertIsNone(self.journal.load())

        self.assertFalse(
            (self.icons / ".bth-asset-pending").exists()
        )

    # ===== OWNERSHIP =====

    def test_persistent_manifest(self):
        self.install("colloid")

        reopened = AssetManifest(
            self.state, self.icons
        )

        self.assertEqual(
            reopened.load(), self.manifest.load()
        )

    def test_manifest_destination_mismatch(self):
        self.install("bibata")

        with self.assertRaises(ValueError):
            AssetManifest(
                self.state, self.root / "other"
            ).load()

    def test_invalid_ownership_rejected(self):
        with self.assertRaises(ValueError):
            self.manifest.save({
                "Colloid-Nord-Dark": "a" * 64
            })

    def test_modified_managed_install_rejected(self):
        self.install("bibata")

        target = (
            self.icons / "Bibata-Modern-Ice/icon.svg"
        )

        target.write_text("modified")

        with self.assertRaises(ValueError):
            self.install("bibata")

        self.assertEqual(target.read_text(), "modified")

    # ===== REMOVAL =====

    def test_complete_removal(self):
        self.install("colloid")
        self.install("bibata")

        self.remove("colloid")
        self.remove("bibata")

        self.assertEqual(self.manifest.load(), {})

        for name in self.staged:
            self.assertFalse(
                (self.icons / name).exists()
            )

    def test_selective_removal(self):
        self.install("colloid")
        self.install("bibata")

        self.remove("colloid")

        self.assertEqual(
            set(self.manifest.load()),
            {"Bibata-Modern-Ice"}
        )

    def test_repeated_removal(self):
        self.install("bibata")
        self.remove("bibata")

        self.assertEqual(
            self.remove("bibata"), "not-owned"
        )

    def test_unrelated_assets_preserved(self):
        self.install("bibata")

        personal = self.icons / "personal.txt"
        personal.write_text("user content")

        self.remove("bibata")

        self.assertEqual(
            personal.read_text(), "user content"
        )

    def test_modified_asset_removal_rejected(self):
        self.install("bibata")

        target = (
            self.icons / "Bibata-Modern-Ice/icon.svg"
        )

        target.write_text("modified")

        with self.assertRaises(ValueError):
            self.remove("bibata")

        self.assertEqual(target.read_text(), "modified")
        self.assertIsNone(self.journal.load())

    def test_unmanaged_removal_refused(self):
        self.icons.mkdir()

        theme = self.icons / "Bibata-Modern-Ice"
        theme.mkdir()

        self.assertEqual(
            self.remove("bibata"), "not-owned"
        )

        self.assertTrue(theme.is_dir())

    def test_reinstall_after_removal(self):
        self.install("bibata")
        self.remove("bibata")

        self.assertEqual(
            self.install("bibata"), "installed"
        )

    # ===== INSTALLATION RECOVERY =====

    def test_interrupted_installation(self):
        self.interrupt_after_one(
            "engine.asset_transaction",
            lambda: self.install("colloid"),
        )

        self.assertEqual(self.manifest.load(), {})
        self.assertIsNotNone(self.journal.load())

        self.assertEqual(
            self.recover(), "installation-recovered"
        )

        self.assertEqual(len(self.manifest.load()), 3)
        self.assertIsNone(self.journal.load())

    def test_corrupted_staging_rejected(self):
        with patch(
            "engine.asset_transaction.rename_noreplace",
            side_effect=RuntimeError("Interrupted"),
        ):
            with self.assertRaisesRegex(
                RuntimeError, "Interrupted"
            ):
                self.install("colloid")

        target = (
            self.icons / ".bth-asset-pending"
            / "Colloid-Nord-Light/icon.svg"
        )

        target.write_text("corrupted")

        with self.assertRaises(ValueError):
            self.recover()

        self.assertEqual(self.manifest.load(), {})

        for name in ASSET_GROUPS["colloid"]:
            self.assertFalse(
                (self.icons / name).exists()
            )

        self.assertIsNotNone(self.journal.load())

    def test_recovery_destination_conflict(self):
        with patch(
            "engine.asset_transaction.rename_noreplace",
            side_effect=RuntimeError("Interrupted"),
        ):
            with self.assertRaisesRegex(
                RuntimeError, "Interrupted"
            ):
                self.install("bibata")

        theme = self.icons / "Bibata-Modern-Ice"
        theme.mkdir()

        personal = theme / "personal.txt"
        personal.write_text("preserve")

        with self.assertRaises(RuntimeError):
            self.recover()

        self.assertEqual(
            personal.read_text(), "preserve"
        )

        self.assertEqual(self.manifest.load(), {})

    def test_repeatable_recovery(self):
        self.assertEqual(
            self.recover(), "nothing-to-recover"
        )

    # ===== REMOVAL RECOVERY =====

    def test_interrupted_removal_before_commit(self):
        self.install("colloid")

        self.interrupt_after_one(
            "engine.asset_removal",
            lambda: self.remove("colloid"),
        )

        self.assertEqual(len(self.manifest.load()), 3)

        self.assertEqual(
            self.recover(), "removal-recovered"
        )

        self.assertEqual(self.manifest.load(), {})
        self.assertIsNone(self.journal.load())

    def test_interrupted_removal_after_commit(self):
        self.install("colloid")

        with patch(
            "engine.asset_removal.shutil.rmtree",
            side_effect=RuntimeError("Interrupted"),
        ):
            with self.assertRaisesRegex(
                RuntimeError, "Interrupted"
            ):
                self.remove("colloid")

        self.assertEqual(self.manifest.load(), {})

        self.assertEqual(
            self.recover(), "removal-recovered"
        )

        self.assertIsNone(self.journal.load())

    def test_recovery_preserves_new_user_theme(self):
        self.install("bibata")

        with patch(
            "engine.asset_removal.shutil.rmtree",
            side_effect=RuntimeError("Interrupted"),
        ):
            with self.assertRaisesRegex(
                RuntimeError, "Interrupted"
            ):
                self.remove("bibata")

        theme = self.icons / "Bibata-Modern-Ice"
        theme.mkdir()

        personal = theme / "personal.txt"
        personal.write_text("new user content")

        self.recover()

        self.assertEqual(
            personal.read_text(), "new user content"
        )

    # ===== LOCKING AND CONFLICT PROTECTION =====

    def test_concurrent_installation_rejected(self):
        with operation_lock(self.state):
            with self.assertRaises(OperationBusy):
                self.install("bibata")

    def test_concurrent_removal_rejected(self):
        self.install("bibata")

        with operation_lock(self.state):
            with self.assertRaises(OperationBusy):
                self.remove("bibata")

    def test_pending_file_transaction_blocks_assets(self):
        pending = self.state / "pending"
        pending.mkdir(parents=True)

        with self.assertRaises(RuntimeError):
            self.install("bibata")

    def test_pending_asset_transaction_blocks_install(self):
        with patch(
            "engine.asset_transaction.rename_noreplace",
            side_effect=RuntimeError("Interrupted"),
        ):
            with self.assertRaisesRegex(
                RuntimeError, "Interrupted"
            ):
                self.install("bibata")

        with self.assertRaises(RuntimeError):
            self.install("colloid")

    def test_atomic_no_overwrite(self):
        source = self.root / "rename-source"
        destination = self.root / "rename-target"

        source.mkdir()
        destination.mkdir()

        with self.assertRaises(FileExistsError):
            rename_noreplace(source, destination)

        self.assertTrue(source.is_dir())
        self.assertTrue(destination.is_dir())


if __name__ == "__main__":
    unittest.main()
