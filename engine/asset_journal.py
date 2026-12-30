import json
import os

from .filesystem import directory_identity

from .asset_manifest import AssetManifest
from .asset_ownership import ASSET_GROUPS
from .backup import atomic_write


class AssetJournal:

    def __init__(self, state=None, icons=None):
        self.manifest = AssetManifest(state, icons)

        self.path = (
            self.manifest.state / "asset-pending.json"
        )

    def validate(self, record):
        if not isinstance(record, dict):
            raise ValueError("Invalid journal")

        if record.get("version") != 2:
            raise ValueError("Unsupported journal version")

        if record.get("icons") != str(self.manifest.icons):
            raise ValueError("Journal destination mismatch")

        operation = record.get("operation")

        if operation not in ("install", "uninstall"):
            raise ValueError("Invalid journal operation")

        group = record.get("group")

        if group not in ASSET_GROUPS:
            raise ValueError("Unknown asset group")

        previous = self.manifest.validate(
            record.get("previous")
        )

        intended = self.manifest.validate(
            record.get("intended")
        )

        names = set(ASSET_GROUPS[group])

        if operation == "install":
            if names.intersection(previous):
                raise ValueError("Assets already owned")

            if not names.issubset(intended):
                raise ValueError("Missing intended ownership")

            unchanged = {
                name: digest
                for name, digest in intended.items()
                if name not in names
            }

            if unchanged != previous:
                raise ValueError("Unrelated ownership changed")

        else:
            if not names.issubset(previous):
                raise ValueError("Assets not owned")

            expected = {
                name: digest
                for name, digest in previous.items()
                if name not in names
            }

            if intended != expected:
                raise ValueError("Invalid removal records")

        identities = record.get("identities")

        if not isinstance(identities, dict):
            raise ValueError("Missing directory identities")

        if set(identities) != names | {"workspace"}:
            raise ValueError("Invalid identity records")

        for identity in identities.values():
            if (
                not isinstance(identity, list)
                or len(identity) != 2
                or any(
                    type(value) is not int or value < 0
                    for value in identity
                )
            ):
                raise ValueError("Invalid directory identity")

        return record

    def load(self):
        if self.path.is_symlink():
            raise ValueError("Unsafe recovery journal")

        if not self.path.exists():
            return None

        return self.validate(
            json.loads(self.path.read_text())
        )

    def begin(self, operation, group, previous, intended):
        workspace = (
            self.manifest.icons / ".bth-asset-pending"
        )

        source = (
            workspace
            if operation == "install"
            else self.manifest.icons
        )

        identities = {
            name: directory_identity(source / name)
            for name in ASSET_GROUPS[group]
        }

        identities["workspace"] = directory_identity(
            workspace
        )

        record = self.validate({
            "version": 2,
            "identities": identities,
            "icons": str(self.manifest.icons),
            "operation": operation,
            "group": group,
            "previous": previous,
            "intended": intended,
        })

        if self.load() is not None:
            raise RuntimeError(
                "Unfinished asset operation detected"
            )

        if self.manifest.load() != previous:
            raise ValueError("Ownership baseline changed")

        atomic_write(
            self.path,
            (
                json.dumps(
                    record,
                    indent=2,
                    sort_keys=True,
                ) + "\n"
            ).encode(),
            mode=0o600,
        )

        return record

    def finish(self):
        record = self.load()

        if record is None:
            return False

        if self.manifest.load() != record["intended"]:
            raise RuntimeError(
                "Intended ownership not committed"
            )

        self.path.unlink()
        return True
