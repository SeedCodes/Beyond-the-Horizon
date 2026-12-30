import os
from pathlib import Path

from .backup import BackupStore, atomic_write
from .locking import operation_lock
from .conflicts import require_clean, fingerprint
from .recovery import finalize_pending
from .paths import INSTALL_STATE, TARGET_ROOTS


class Transaction:

    def __init__(self, state=None, roots=None, force=False):
        self.state = Path(state or INSTALL_STATE)
        self.roots = dict(roots or TARGET_ROOTS)
        self.pending = self.state / "pending"
        self.force = force

    def __enter__(self):
        self.lock = operation_lock(self.state)
        self.lock.__enter__()

        try:
            if os.path.lexists(
                self.state / "asset-pending.json"
            ):
                raise RuntimeError(
                    "Unfinished asset transaction. "
                    "Recovery required."
                )

            if os.path.lexists(self.pending):
                raise RuntimeError(
                    "Unfinished transaction detected. "
                    "Recovery required."
                )

            self.originals = BackupStore(
                self.state, self.roots
            )

            if not self.force:
                require_clean(self.originals)

            self.snapshot = BackupStore(
                self.pending, self.roots
            )

            self.previous_manifest = (
                self.originals.manifest.read_bytes()
                if self.originals.manifest.exists()
                else None
            )

            self.pending.mkdir(mode=0o700)

            if self.previous_manifest is not None:
                atomic_write(
                    self.pending / "previous-manifest.json",
                    self.previous_manifest
                )

            return self

        except BaseException:
            self.lock.__exit__(None, None, None)
            raise

    def apply(self, root, relative, data, mode=0o644):
        self.snapshot.capture(root, relative)
        self.originals.apply(root, relative, data, mode)

        target = self.originals.target(root, relative)

        self.originals.records["files"][str(target)][
            "installed"
        ] = fingerprint(target)

        self.originals.save()

    def __exit__(self, exc_type, exc, traceback):

        try:
            if exc_type is not None:
                self.snapshot.restore_all()

                if self.previous_manifest is None:
                    self.originals.manifest.unlink(
                        missing_ok=True
                    )
                else:
                    atomic_write(
                        self.originals.manifest,
                        self.previous_manifest
                    )

            if exc_type is None:
                operation = self.state / "operation.json"

                if operation.is_file() and not operation.is_symlink():
                    import json

                    record = json.loads(operation.read_text())

                    if (
                        record.get("operation") == "install"
                        and record.get("phase") == "files"
                    ):
                        record["phase"] = "complete"

                        atomic_write(
                            operation,
                            (json.dumps(record, indent=2) + "\n").encode()
                        )

            finalize_pending(self.pending)

        finally:
            self.lock.__exit__(None, None, None)

        return False
