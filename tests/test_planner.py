import tempfile
import unittest
from pathlib import Path

from engine.planner import (
    FileOperation,
    InstallPlan,
    build_base_plan,
)
from engine.restore import uninstall
from engine.conflicts import ConfigurationConflict


class PlannerTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.config = self.root / "config"
        self.config.mkdir()

        self.state = self.root / "state"
        self.roots = {"config": self.config}

        self.plan = build_base_plan()

    def execute(self):
        return self.plan.execute(
            self.state, self.roots
        )

    def test_expected_module_counts(self):
        self.assertEqual(
            self.plan.summary(),
            {
                "panel": 28,
                "dock": 27,
                "workspaces": 4,
                "terminal": 2,
            }
        )

    def test_complete_base_installation(self):
        self.assertEqual(self.execute(), 61)

        for op in self.plan.operations:
            target = self.config / op.relative
            self.assertTrue(target.is_file())
            self.assertEqual(
                target.read_bytes(), op.data
            )

    def test_complete_base_rollback(self):
        original = self.config / (
            self.plan.operations[0].relative
        )

        original.parent.mkdir(
            parents=True, exist_ok=True
        )
        original.write_bytes(b"original configuration")

        self.execute()

        self.assertEqual(
            uninstall(self.state, self.roots), 61
        )

        self.assertEqual(
            original.read_bytes(),
            b"original configuration"
        )

        remaining = [
            p for p in self.config.rglob("*")
            if p.is_file()
        ]

        self.assertEqual(remaining, [original])

    def test_base_reinstallation(self):
        self.execute()

        manifest = self.state / "manifest.json"
        before = manifest.read_bytes()

        self.execute()

        self.assertEqual(
            manifest.read_bytes(), before
        )

    def test_modified_configuration_protected(self):
        self.execute()

        target = self.config / (
            self.plan.operations[0].relative
        )
        target.write_bytes(b"user modification")

        with self.assertRaises(ConfigurationConflict):
            self.execute()

        self.assertEqual(
            target.read_bytes(), b"user modification"
        )

    def test_duplicate_destination_rejected(self):
        plan = InstallPlan()

        op = FileOperation(
            "panel", "config", "settings", b"test"
        )

        plan.add(op)

        with self.assertRaises(ValueError):
            plan.add(op)

    def test_unsafe_destination_rejected(self):
        plan = InstallPlan()

        with self.assertRaises(ValueError):
            plan.add(FileOperation(
                "panel", "config",
                "../outside", b"unsafe"
            ))

    def test_unrelated_configuration_preserved(self):
        unrelated = self.config / "personal.conf"
        unrelated.write_bytes(b"personal settings")

        self.execute()
        uninstall(self.state, self.roots)

        self.assertEqual(
            unrelated.read_bytes(),
            b"personal settings"
        )


if __name__ == "__main__":
    unittest.main()
