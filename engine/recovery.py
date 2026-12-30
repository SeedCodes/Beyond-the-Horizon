import os
import shutil
import uuid
from pathlib import Path

from .backup import BackupStore, atomic_write
from .locking import operation_lock
from .paths import INSTALL_STATE, TARGET_ROOTS


def finalize_pending(pending):
    retired = pending.with_name(
        "retired-" + uuid.uuid4().hex
    )

    pending.rename(retired)
    shutil.rmtree(retired)


def recover(state=None, roots=None):
    state = Path(state or INSTALL_STATE)
    roots = dict(roots or TARGET_ROOTS)

    with operation_lock(state):
        if os.path.lexists(
            state / "asset-pending.json"
        ):
            raise RuntimeError(
                "Unfinished asset transaction"
            )

        pending = state / "pending"

        if not pending.exists():
            return 0

        if pending.is_symlink():
            raise ValueError("Unsafe pending directory")

        operation = state / "operation.json"

        if operation.is_file() and not operation.is_symlink():
            import json

            record = json.loads(operation.read_text())

            if (
                record.get("operation") == "install"
                and record.get("phase") == "complete"
            ):
                finalize_pending(pending)
                return 0

        snapshot = BackupStore(pending, roots)
        previous = pending / "previous-manifest.json"
        manifest = state / "manifest.json"

        # No captured files means no target writes occurred.
        if not snapshot.manifest.exists():
            finalize_pending(pending)
            return 0

        previous_data = (
            previous.read_bytes()
            if previous.exists()
            else None
        )

        restored = snapshot.restore_all()

        if previous_data is not None:
            atomic_write(manifest, previous_data)
        else:
            manifest.unlink(missing_ok=True)

        finalize_pending(pending)

        return restored
