import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.coordinator import Coordinator
from engine.planner import InstallPlan, FileOperation
from engine.asset_ownership import ASSET_GROUPS
from engine.asset_manifest import AssetManifest
from engine.locking import operation_lock, OperationBusy
from engine.asset_transaction import install_asset_group


class CoordinatorTests(unittest.TestCase):

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.state = self.root / "state"

        self.roots = {
            name: self.root / name
            for name in ("home", "config", "data")
        }

        for path in self.roots.values():
            path.mkdir()

        self.coordinator = Coordinator(
            self.state, self.roots
        )

        self.staged = {}

        for group, names in ASSET_GROUPS.items():
            parent = self.root / "staging" / group
            parent.mkdir(parents=True)

            for name in names:
                theme = parent / name
                theme.mkdir()

                (theme / "index.theme").write_text(
                    f"[Icon Theme]\nName={name}\n"
                )

                (theme / "icon.svg").write_text("<svg/>")
                self.staged[name] = theme

        self.target = self.roots["home"] / ".zshrc"
        self.target.write_bytes(b"original")
        self.target.chmod(0o640)

    def plan(self):
        plan = InstallPlan()
        plan.add(FileOperation(
            "terminal", "home",
            ".zshrc", b"installed"
        ))
        return plan

    def install(self):
        return self.coordinator.install(
            self.plan(), self.staged
        )

    def owned(self):
        return AssetManifest(
            self.state, self.coordinator.icons
        ).load()

    def test_complete_lifecycle(self):
        self.assertEqual(self.install(), 1)
        self.assertEqual(len(self.owned()), 4)
        self.assertEqual(
            self.target.read_bytes(), b"installed"
        )

        self.assertEqual(
            self.coordinator.uninstall(), 1
        )

        self.assertEqual(self.owned(), {})
        self.assertEqual(
            self.target.read_bytes(), b"original"
        )
        self.assertEqual(
            self.target.stat().st_mode & 0o777, 0o640
        )
        self.assertFalse(
            self.coordinator.journal.exists()
        )

    def test_reinstallation(self):
        self.install()
        previous = self.owned()
        self.install()
        self.assertEqual(self.owned(), previous)
        self.coordinator.uninstall()
        self.assertEqual(
            self.target.read_bytes(), b"original"
        )

    def test_unmanaged_assets_preserved(self):
        name = "Bibata-Modern-Ice"
        self.coordinator.icons.mkdir()

        shutil.copytree(
            self.staged[name],
            self.coordinator.icons / name
        )

        self.install()
        self.assertNotIn(name, self.owned())
        self.coordinator.uninstall()

        self.assertTrue(
            (self.coordinator.icons / name).is_dir()
        )

    def test_missing_stage_preflight(self):
        self.staged.clear()

        with self.assertRaises(ValueError):
            self.install()

        self.assertEqual(self.owned(), {})
        self.assertEqual(
            self.target.read_bytes(), b"original"
        )
        self.assertFalse(
            self.coordinator.journal.exists()
        )

    def test_orphan_workspace_refused(self):
        orphan = (
            self.coordinator.icons / ".bth-asset-pending"
        )
        orphan.mkdir(parents=True)
        marker = orphan / "personal.txt"
        marker.write_text("preserve")

        with self.assertRaises(RuntimeError):
            self.install()

        self.assertEqual(
            marker.read_text(), "preserve"
        )

    def test_asset_phase_failure_recovery(self):
        calls = 0

        def interrupt(*args, **kwargs):
            nonlocal calls
            calls += 1

            if calls == 2:
                raise RuntimeError("Injected failure")

            return install_asset_group(*args, **kwargs)

        with patch(
            "engine.coordinator.install_asset_group",
            side_effect=interrupt
        ):
            with self.assertRaises(RuntimeError):
                self.install()

        self.assertTrue(
            self.coordinator.journal.exists()
        )

        self.assertEqual(
            self.coordinator.recover(),
            "installation-assets-rolled-back"
        )

        self.assertEqual(self.owned(), {})
        self.assertEqual(
            self.target.read_bytes(), b"original"
        )

    def test_uninstall_interruption_recovery(self):
        self.install()

        with patch(
            "engine.coordinator.uninstall_asset_group",
            side_effect=RuntimeError("Interrupted")
        ):
            with self.assertRaises(RuntimeError):
                self.coordinator.uninstall()

        self.assertEqual(
            self.coordinator.recover(),
            "uninstallation-recovered"
        )

        self.assertEqual(self.owned(), {})
        self.assertEqual(
            self.target.read_bytes(), b"original"
        )

    def test_modified_files_protected(self):
        self.install()
        self.target.write_bytes(b"user edit")

        with self.assertRaises(RuntimeError):
            self.coordinator.uninstall()

        self.assertEqual(
            self.target.read_bytes(), b"user edit"
        )
        self.assertEqual(len(self.owned()), 4)

    def test_concurrent_coordinator_rejected(self):
        with operation_lock(
            self.coordinator.coordinator_lock
        ):
            with self.assertRaises(OperationBusy):
                self.install()

    def test_tracked_precommit_interruption_rolled_back(self):
        with patch.object(
            InstallPlan, "execute",
            side_effect=RuntimeError("Interrupted")
        ):
            with self.assertRaises(RuntimeError):
                self.install()

        self.assertEqual(len(self.owned()), 4)

        self.assertEqual(
            self.coordinator.recover(),
            "installation-assets-rolled-back"
        )

        self.assertEqual(len(self.owned()), 0)
        self.assertFalse(
            self.coordinator.journal.exists()
        )
        self.coordinator.ensure_idle()

    def test_ambiguous_legacy_commit_preserved(self):
        with patch.object(
            InstallPlan, "execute",
            side_effect=RuntimeError("Interrupted")
        ):
            with self.assertRaises(RuntimeError):
                self.install()

        record = self.coordinator.load()
        record.pop("commit_tracking", None)
        self.coordinator.save(record)

        with self.assertRaisesRegex(
            RuntimeError, "Ambiguous file commit"
        ):
            self.coordinator.recover()

        self.assertEqual(len(self.owned()), 4)
        self.assertTrue(
            self.coordinator.journal.exists()
        )

    def test_recovery_is_repeatable(self):
        for _ in range(2):
            self.assertEqual(
                self.coordinator.recover(),
                "nothing-to-recover"
            )


if __name__ == "__main__":
    unittest.main()
