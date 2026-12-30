import tempfile
import unittest
from pathlib import Path

from engine.paths import PROJECT
from engine.planner import InstallPlan
from engine.horizon import add_horizon, desktop_field
from engine.applications import add_visibility, add_favorites
from engine.installer import build_install_plan
from engine.restore import uninstall


class UnifiedInstallerTests(unittest.TestCase):

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)

        self.root = Path(temporary.name)
        self.state = self.root / "state"
        self.share = self.root / "system-share"

        self.roots = {
            name: self.root / name
            for name in ("home", "config", "data")
        }

        for path in self.roots.values():
            path.mkdir()

        shortcut = (
            self.share / "cosmic/"
            "com.system76.CosmicSettings."
            "Shortcuts/v1/system_actions"
        )

        shortcut.parent.mkdir(parents=True)

        shortcut.write_text(
            '(\n'
            '    AppLibrary: "cosmic-app-library",\n'
            '    Terminal: "cosmic-term",\n'
            ')\n'
        )

        applications = self.share / "applications"
        applications.mkdir()

        (
            applications
            / "com.system76.CosmicAppLibrary.desktop"
        ).write_text(
            "[Desktop Entry]\n"
            "Name=Applications\n"
            "Exec=cosmic-app-library\n"
            "Icon=original-icon\n"
            "NoDisplay=true\n"
            "[Desktop Action Example]\n"
            "Exec=other-command\n"
        )

        for name in ("firefox", "rofi"):
            (applications / f"{name}.desktop").write_text(
                "[Desktop Entry]\n"
                f"Name={name}\n"
                f"Exec={name}\n"
            )

    def plan(self):
        return build_install_plan(
            PROJECT, self.roots,
            identity="TEST",
            system_share=self.share,
        )

    def test_desktop_action_preservation(self):
        text = (
            "[Desktop Entry]\n"
            "Exec=old\n"
            "[Desktop Action Example]\n"
            "Exec=preserve\n"
        )

        result = desktop_field(text, "Exec", "new")

        self.assertIn("Exec=new\n", result)
        self.assertIn("Exec=preserve\n", result)

    def test_horizon_runtime_planning(self):
        plan = InstallPlan()

        add_horizon(
            plan, PROJECT,
            self.roots, self.share,
        )

        paths = {
            op.relative for op in plan.operations
        }

        self.assertIn(".local/bin/horizon", paths)

        self.assertIn(
            "beyond-the-horizon/horizon/launch.sh",
            paths,
        )

        self.assertFalse(
            any("__pycache__" in path for path in paths)
        )

    def test_wrapper_is_portable(self):
        plan = InstallPlan()

        add_horizon(
            plan, PROJECT,
            self.roots, self.share,
        )

        wrapper = next(
            op for op in plan.operations
            if op.relative == ".local/bin/horizon"
        )

        self.assertEqual(wrapper.mode, 0o755)
        self.assertNotIn(
            str(PROJECT).encode(), wrapper.data
        )

    def test_visibility_preserves_user_override(self):
        target = (
            self.roots["data"]
            / "applications/rofi.desktop"
        )

        target.parent.mkdir()
        target.write_text("user override")

        plan = InstallPlan()

        add_visibility(
            plan, PROJECT,
            self.roots, self.share,
        )

        self.assertFalse(any(
            op.relative == "applications/rofi.desktop"
            for op in plan.operations
        ))

        self.assertEqual(
            target.read_text(), "user override"
        )

    def test_favorites_filtering(self):
        plan = InstallPlan()

        add_favorites(
            plan, PROJECT,
            self.roots, self.share,
        )

        self.assertEqual(len(plan.operations), 1)

        self.assertIn(
            b'"firefox"', plan.operations[0].data
        )

        self.assertNotIn(
            b"com.microsoft.VSCode",
            plan.operations[0].data,
        )

    def test_plan_does_not_modify_destinations(self):
        self.plan()

        for path in self.roots.values():
            self.assertEqual(list(path.iterdir()), [])

        self.assertFalse(self.state.exists())

    def test_complete_file_lifecycle(self):
        original = self.roots["home"] / ".zshrc"
        original.write_bytes(b"original shell config\n")
        original.chmod(0o640)

        plan = self.plan()

        count = plan.execute(
            self.state, self.roots
        )

        self.assertEqual(
            count, len(plan.operations)
        )

        wrapper = (
            self.roots["home"] / ".local/bin/horizon"
        )

        self.assertTrue(wrapper.is_file())

        # Reinstall using a freshly generated plan.
        self.plan().execute(
            self.state, self.roots
        )

        uninstall(self.state, self.roots)

        self.assertEqual(
            original.read_bytes(),
            b"original shell config\n",
        )

        self.assertEqual(
            original.stat().st_mode & 0o777,
            0o640,
        )

        self.assertFalse(wrapper.exists())

    def test_native_integration_restoration(self):
        plan = InstallPlan()

        add_horizon(
            plan, PROJECT,
            self.roots, self.share,
        )

        plan.execute(self.state, self.roots)

        desktop = (
            self.roots["data"] / "applications"
            / "com.system76.CosmicAppLibrary.desktop"
        )

        self.assertIn(
            "Icon=horizon-launcher",
            desktop.read_text(),
        )

        self.assertIn(
            "Exec=other-command",
            desktop.read_text(),
        )

        uninstall(self.state, self.roots)

        self.assertFalse(desktop.exists())


if __name__ == "__main__":
    unittest.main()
