import tempfile
import tomllib
import unittest
from pathlib import Path

from engine.planner import InstallPlan
from engine.terminal import add_terminal_shell
from engine.restore import uninstall


class TerminalTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.home = self.root / "home"
        self.config = self.home / ".config"
        self.config.mkdir(parents=True)

        self.state = self.root / "state"

        self.roots = {
            "home": self.home,
            "config": self.config,
        }

        self.plan = InstallPlan()
        add_terminal_shell(self.plan, "TESTUSER")

    def test_expected_operations(self):
        self.assertEqual(len(self.plan.operations), 2)

    def test_identity_substitution(self):
        operation = self.plan.operations[1]

        self.assertIn(b"TESTUSER", operation.data)
        self.assertNotIn(b"@IDENTITY@", operation.data)

    def test_valid_starship_toml(self):
        operation = self.plan.operations[1]
        tomllib.loads(operation.data.decode())

    def test_invalid_identity_rejected(self):
        with self.assertRaises(ValueError):
            add_terminal_shell(
                InstallPlan(), "invalid\nidentity"
            )

    def test_terminal_installation(self):
        self.plan.execute(self.state, self.roots)

        self.assertTrue((self.home / ".zshrc").is_file())

        self.assertIn(
            "TESTUSER",
            (self.config / "starship.toml").read_text()
        )

    def test_original_shell_restored(self):
        target = self.home / ".zshrc"
        target.write_bytes(b"# original shell")

        self.plan.execute(self.state, self.roots)
        uninstall(self.state, self.roots)

        self.assertEqual(
            target.read_bytes(), b"# original shell"
        )

        self.assertFalse(
            (self.config / "starship.toml").exists()
        )


if __name__ == "__main__":
    unittest.main()
