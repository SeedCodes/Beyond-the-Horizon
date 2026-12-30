import hashlib
import tempfile
import unittest
from pathlib import Path

from engine.appearance import (
    add_appearance,
    BUNDLE,
    WALLPAPER,
)
from engine.planner import InstallPlan
from engine.restore import uninstall


class AppearanceTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.config = self.root / "config"
        self.data = self.root / "data"
        self.state = self.root / "state"

        self.roots = {
            "config": self.config,
            "data": self.data,
        }

        self.plan = InstallPlan()

        add_appearance(
            self.plan,
            data_root=self.data,
        )

    def execute(self):
        return self.plan.execute(
            self.state, self.roots
        )

    def test_expected_operations(self):
        self.assertEqual(
            len(self.plan.operations), 152
        )

    def test_complete_installation(self):
        self.assertEqual(self.execute(), 152)

        for op in self.plan.operations:
            target = (
                self.roots[op.root] / op.relative
            )

            self.assertTrue(target.is_file())
            self.assertEqual(
                target.read_bytes(), op.data
            )

    def test_wallpaper_integrity(self):
        self.execute()

        wallpaper = (
            self.data
            / "beyond-the-horizon/wallpapers"
            / WALLPAPER
        )

        digest = hashlib.sha256(
            wallpaper.read_bytes()
        ).hexdigest()

        self.assertEqual(
            digest,
            "cc6737c9805a9c3fee27a9771e43f06d7094b76a41a0521d2cbd837233479863"
        )

    def test_portable_wallpaper_resolution(self):
        expected = str(
            self.data
            / "beyond-the-horizon/wallpapers"
            / WALLPAPER
        ).encode()

        self.execute()

        destinations = [
            f"cosmic/{BUNDLE}.Background/v1/base",
            "cosmic/com.system76.CosmicBackground.Dark/v1/base",
            "cosmic/com.system76.CosmicBackground.Dark/v1/all",
        ]

        for relative in destinations:
            content = (
                self.config / relative
            ).read_bytes()

            self.assertIn(expected, content)
            self.assertNotIn(
                b"@WALLPAPER_PATH@", content
            )

    def test_theme_asset_references(self):
        self.execute()

        for component in (
            "com.system76.CosmicTheme.Dark",
            "com.system76.CosmicTheme.Dark.Builder",
            f"{BUNDLE}.Theme",
            f"{BUNDLE}.Builder",
        ):
            directory = (
                self.config / "cosmic"
                / component / "v2"
            )

            self.assertEqual(
                (directory / "icon_theme")
                .read_text().strip(),
                '"Colloid-Nord-Dark"'
            )

            self.assertEqual(
                (directory / "cursor_theme")
                .read_text().strip(),
                'Some("Bibata-Modern-Ice")'
            )

    def test_reinstallation(self):
        self.execute()

        manifest = self.state / "manifest.json"
        original = manifest.read_bytes()

        self.execute()

        self.assertEqual(
            manifest.read_bytes(), original
        )

    def test_complete_rollback(self):
        original = (
            self.config
            / "cosmic/com.system76.CosmicTheme.Dark/v2/name"
        )

        original.parent.mkdir(
            parents=True, exist_ok=True
        )

        original.write_bytes(b'"Original Theme"')

        self.execute()

        self.assertEqual(
            uninstall(self.state, self.roots),
            152
        )

        self.assertEqual(
            original.read_bytes(),
            b'"Original Theme"'
        )

        remaining = [
            p for root in self.roots.values()
            for p in root.rglob("*")
            if p.is_file()
        ]

        self.assertEqual(remaining, [original])

    def test_relative_data_root_rejected(self):
        with self.assertRaises(ValueError):
            add_appearance(
                InstallPlan(),
                data_root=Path("relative/data"),
            )


if __name__ == "__main__":
    unittest.main()
