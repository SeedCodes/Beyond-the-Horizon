import hashlib
import json
import os
import re
import stat
import tempfile
from pathlib import Path

from .paths import INSTALL_STATE, TARGET_ROOTS


def checksum(data):
    return hashlib.sha256(data).hexdigest()


def atomic_write(path, data, mode=0o600):
    path.parent.mkdir(parents=True, exist_ok=True)

    fd, temporary = tempfile.mkstemp(
        prefix=".bth-", dir=path.parent
    )

    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            os.fchmod(stream.fileno(), mode)
            stream.flush()
            os.fsync(stream.fileno())

        os.replace(temporary, path)

    finally:
        Path(temporary).unlink(missing_ok=True)


class BackupStore:

    def __init__(self, state=None, roots=None):
        self.state = Path(state or INSTALL_STATE)
        self.roots = dict(roots or TARGET_ROOTS)
        self.manifest = self.state / "manifest.json"
        self.objects = self.state / "objects"

        for path in (
            self.manifest,
            self.objects,
            self.state,
            *self.state.parents,
        ):
            if path.is_symlink():
                raise ValueError(f"Unsafe backup path: {path}")

        if self.manifest.exists():
            self.records = json.loads(
                self.manifest.read_text()
            )

            if self.records.get("version") != 1:
                raise ValueError("Unsupported manifest version")
        else:
            self.records = {
                "version": 1,
                "files": {},
            }

    def target(self, root, relative):
        relative = Path(relative)

        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Unsafe relative path")

        if not relative.parts:
            raise ValueError("Empty target path")

        base = Path(self.roots[root])
        target = base / relative

        for path in (target, *target.parents):
            if path.is_symlink():
                raise ValueError(f"Symbolic link refused: {path}")

        if target.exists() and not target.is_file():
            raise ValueError(f"Not a regular file: {target}")

        return target

    def save(self):
        atomic_write(
            self.manifest,
            (json.dumps(self.records, indent=2) + "\n").encode(),
        )

    def capture(self, root, relative):
        target = self.target(root, relative)
        key = str(target)

        if key in self.records["files"]:
            return self.records["files"][key]

        record = {
            "root": root,
            "relative": str(relative),
            "existed": target.exists(),
        }

        if target.exists():
            data = target.read_bytes()
            digest = checksum(data)

            atomic_write(self.objects / digest, data)

            record.update({
                "sha256": digest,
                "mode": stat.S_IMODE(target.stat().st_mode),
            })

        self.records["files"][key] = record

        try:
            self.save()
        except Exception:
            del self.records["files"][key]
            raise

        return record

    def apply(self, root, relative, data, mode=0o644):
        target = self.target(root, relative)
        self.capture(root, relative)
        atomic_write(target, data, mode)

    def restore_all(self):
        prepared = []

        for key, record in self.records["files"].items():
            target = self.target(
                record["root"], record["relative"]
            )

            if str(target) != key:
                raise ValueError(
                    f"Backup destination mismatch: {target}"
                )

            data = None

            if record["existed"]:
                digest = record["sha256"]

                if not isinstance(digest, str) or not re.fullmatch(
                    r"[0-9a-f]{64}", digest
                ):
                    raise ValueError("Invalid backup checksum")

                object_path = self.objects / digest

                if object_path.is_symlink():
                    raise ValueError("Unsafe backup object")

                data = object_path.read_bytes()

                if checksum(data) != digest:
                    raise ValueError(
                        f"Corrupted backup: {target}"
                    )

            prepared.append((target, record, data))

        for target, record, data in reversed(prepared):
            if record["existed"]:
                atomic_write(target, data, record["mode"])
            else:
                target.unlink(missing_ok=True)

        return len(prepared)
