import tempfile
import unittest
from pathlib import Path

from engine.assets import (
    inspect_asset_tree,
    inspect_colloid_group,
    repair_staged_colloid,
    COLLOID_GROUP,
)


class AssetTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.theme = self.make_theme("Test-Theme")

    def make_theme(self, name):
        theme = self.root / name
        theme.mkdir()

        (theme / "index.theme").write_text(
            f"[Icon Theme]\nName={name}\n"
        )

        (theme / "icon.svg").write_text("<svg/>")
        return theme

    def test_valid_tree(self):
        result = inspect_asset_tree(self.theme)

        self.assertEqual(result["files"], 2)
        self.assertEqual(result["links"], 0)
        self.assertEqual(len(result["sha256"]), 64)

    def test_deterministic_fingerprint(self):
        self.assertEqual(
            inspect_asset_tree(self.theme),
            inspect_asset_tree(self.theme),
        )

    def test_modified_content_detected(self):
        before = inspect_asset_tree(self.theme)

        (self.theme / "icon.svg").write_text(
            "<svg>modified</svg>"
        )

        after = inspect_asset_tree(self.theme)

        self.assertNotEqual(
            before["sha256"], after["sha256"]
        )

    def test_internal_link_allowed(self):
        (self.theme / "alias.svg").symlink_to(
            "icon.svg"
        )

        result = inspect_asset_tree(self.theme)
        self.assertEqual(result["links"], 1)

    def test_broken_link_rejected(self):
        (self.theme / "broken.svg").symlink_to(
            "missing.svg"
        )

        with self.assertRaises(ValueError):
            inspect_asset_tree(self.theme)

    def test_cyclic_link_rejected(self):
        (self.theme / "a.svg").symlink_to("b.svg")
        (self.theme / "b.svg").symlink_to("a.svg")

        with self.assertRaises(ValueError):
            inspect_asset_tree(self.theme)

    def test_absolute_link_rejected(self):
        (self.theme / "alias.svg").symlink_to(
            self.theme / "icon.svg"
        )

        with self.assertRaises(ValueError):
            inspect_asset_tree(self.theme)

    def test_unapproved_sibling_rejected(self):
        self.make_theme("Other-Theme")

        (self.theme / "alias.svg").symlink_to(
            "../Other-Theme/icon.svg"
        )

        with self.assertRaises(ValueError):
            inspect_asset_tree(self.theme)

    def test_approved_sibling_allowed(self):
        self.make_theme("Other-Theme")

        (self.theme / "alias.svg").symlink_to(
            "../Other-Theme/icon.svg"
        )

        result = inspect_asset_tree(
            self.theme,
            siblings=("Other-Theme",),
        )

        self.assertEqual(result["links"], 1)

    def test_missing_metadata_rejected(self):
        (self.theme / "index.theme").unlink()

        with self.assertRaises(ValueError):
            inspect_asset_tree(self.theme)

    def test_colloid_group_validation(self):
        for name in COLLOID_GROUP:
            self.make_theme(name)

        dark = self.root / "Colloid-Nord-Dark"

        (dark / "shared.svg").symlink_to(
            "../Colloid-Nord-Light/icon.svg"
        )

        result = inspect_colloid_group(self.root)

        self.assertEqual(
            set(result), set(COLLOID_GROUP)
        )

    def make_repair_directory(self):
        theme = self.make_theme(
            "Colloid-Nord-Light"
        )

        directory = theme / "apps/scalable"
        directory.mkdir(parents=True)

        return directory

    def test_known_staged_defect_repaired(self):
        directory = self.make_repair_directory()

        alias = directory / "kerry.svg"
        alias.symlink_to("search.svg")

        self.assertTrue(
            repair_staged_colloid(self.root)
        )

        self.assertFalse(alias.is_symlink())

        self.assertFalse(
            repair_staged_colloid(self.root)
        )

    def test_valid_alias_preserved(self):
        directory = self.make_repair_directory()

        (directory / "search.svg").write_text(
            "<svg/>"
        )

        alias = directory / "kerry.svg"
        alias.symlink_to("search.svg")

        self.assertFalse(
            repair_staged_colloid(self.root)
        )

        self.assertTrue(alias.is_symlink())

    def test_unexpected_alias_rejected(self):
        directory = self.make_repair_directory()

        alias = directory / "kerry.svg"
        alias.symlink_to("unexpected.svg")

        with self.assertRaises(ValueError):
            repair_staged_colloid(self.root)

        self.assertTrue(alias.is_symlink())


if __name__ == "__main__":
    unittest.main()
