import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.coordinator import Coordinator
from engine.planner import InstallPlan, FileOperation


class CommitBoundaryTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

        root = Path(self.tmp.name)

        self.roots = {
            name: root / name
            for name in ("home", "config", "data")
        }

        for path in self.roots.values():
            path.mkdir()

        self.state = root / "state"
        self.coordinator = Coordinator(
            self.state, self.roots
        )

        self.target = self.roots["home"] / "example"
        self.target.write_bytes(b"original")

        self.plan = InstallPlan()
        self.plan.add(FileOperation(
            "test", "home", "example", b"installed"
        ))

        self.coordinator.save({
            "version": 1,
            "operation": "install",
            "phase": "files",
            "commit_tracking": True,
            "roots": self.coordinator.root_record(),
            "groups": [],
            "previous_assets": {},
        })

    def test_committed_recovery(self):
        with patch(
            "engine.transaction.finalize_pending",
            side_effect=RuntimeError("Interrupted")
        ):
            with self.assertRaises(RuntimeError):
                self.plan.execute(
                    self.state, self.roots
                )

        self.assertEqual(
            self.coordinator.load()["phase"],
            "complete"
        )

        self.coordinator.recover()

        self.assertEqual(
            self.target.read_bytes(), b"installed"
        )

        self.coordinator.ensure_idle()

    def test_interruption_before_file_transaction(self):
        self.coordinator.recover()

        self.assertEqual(
            self.target.read_bytes(), b"original"
        )

        self.coordinator.ensure_idle()

    def test_interrupted_file_transaction(self):
        from engine.transaction import Transaction

        tx = Transaction(self.state, self.roots)
        tx.__enter__()

        try:
            tx.apply("home", "example", b"interrupted")
        finally:
            # Simulate termination before transaction exit.
            tx.lock.__exit__(None, None, None)

        self.coordinator.recover()

        self.assertEqual(
            self.target.read_bytes(), b"original"
        )

        self.coordinator.ensure_idle()


if __name__ == "__main__":
    unittest.main()
