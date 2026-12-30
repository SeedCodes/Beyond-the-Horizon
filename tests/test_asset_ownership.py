import tempfile
import unittest
from pathlib import Path

from engine.asset_ownership import (
    ASSET_GROUPS,
    plan_asset_group,
)


class AssetOwnershipTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.icons = self.root / "icons"
        self.icons.mkdir()

    def make_theme(self, name):
        theme = self.icons / name
        theme.mkdir()

        (theme / "index.theme").write_text(
            f"[Icon Theme]\nName={name}\n"
        )

        (theme / "icon.svg").write_text("<svg/>")

        return theme

    def make_group(self, group):
        for name in ASSET_GROUPS[group]:
            self.make_theme(name)

    def ownership(self, group):
        result = plan_asset_group(
            self.icons, group
        )

        return {
            name: details["sha256"]
            for name, details
            in result["fingerprints"].items()
        }

    def test_clean_colloid_installation(self):
        result = plan_asset_group(
            self.icons, "colloid"
        )

        self.assertEqual(
            result["action"], "install"
        )

        self.assertEqual(
            len(result["themes"]), 3
        )

    def test_clean_bibata_installation(self):
        result = plan_asset_group(
            self.icons, "bibata"
        )

        self.assertEqual(
            result["action"], "install"
        )

    def test_unmanaged_assets_preserved(self):
        self.make_group("colloid")

        result = plan_asset_group(
            self.icons, "colloid"
        )

        self.assertEqual(
            result["action"], "reuse-unmanaged"
        )

    def test_managed_assets_reused(self):
        self.make_group("colloid")

        owned = self.ownership("colloid")

        result = plan_asset_group(
            self.icons, "colloid", owned
        )

        self.assertEqual(
            result["action"], "reuse-managed"
        )

    def test_modified_managed_assets_rejected(self):
        self.make_group("bibata")

        owned = self.ownership("bibata")

        target = (
            self.icons
            / "Bibata-Modern-Ice/icon.svg"
        )

        target.write_text("<svg>changed</svg>")

        with self.assertRaisesRegex(
            ValueError, "Managed asset modified"
        ):
            plan_asset_group(
                self.icons, "bibata", owned
            )

    def test_partial_group_rejected(self):
        self.make_theme("Colloid-Nord-Dark")

        with self.assertRaisesRegex(
            ValueError, "Partial asset group"
        ):
            plan_asset_group(
                self.icons, "colloid"
            )

    def test_incomplete_ownership_rejected(self):
        self.make_group("colloid")

        owned = self.ownership("colloid")
        del owned["Colloid-Nord-Light"]

        with self.assertRaisesRegex(
            ValueError, "Incomplete ownership"
        ):
            plan_asset_group(
                self.icons, "colloid", owned
            )

    def test_missing_managed_assets_rejected(self):
        owned = {
            "Bibata-Modern-Ice": "a" * 64
        }

        with self.assertRaisesRegex(
            ValueError, "Managed assets missing"
        ):
            plan_asset_group(
                self.icons, "bibata", owned
            )

    def test_invalid_unmanaged_assets_rejected(self):
        theme = self.make_theme(
            "Bibata-Modern-Ice"
        )

        (theme / "broken.svg").symlink_to(
            "missing.svg"
        )

        with self.assertRaises(ValueError):
            plan_asset_group(
                self.icons, "bibata"
            )

    def test_symbolic_icon_root_rejected(self):
        alias = self.root / "alias"
        alias.symlink_to(self.icons)

        with self.assertRaises(ValueError):
            plan_asset_group(alias, "bibata")

    def test_unknown_group_rejected(self):
        with self.assertRaises(ValueError):
            plan_asset_group(
                self.icons, "unknown"
            )

    def test_planning_is_read_only(self):
        self.make_group("colloid")

        before = self.ownership("colloid")

        plan_asset_group(
            self.icons, "colloid", before
        )

        after = self.ownership("colloid")

        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
