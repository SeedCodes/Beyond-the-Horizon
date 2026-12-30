import json
import re
from pathlib import Path

from .backup import atomic_write
from .paths import INSTALL_STATE, DATA
from .asset_ownership import ASSET_GROUPS


class AssetManifest:

    def __init__(self, state=None, icons=None):
        self.state = Path(
            INSTALL_STATE if state is None else state
        )

        self.icons = Path(
            DATA / "icons" if icons is None else icons
        )

        if not self.state.is_absolute():
            raise ValueError("State must be absolute")

        if not self.icons.is_absolute():
            raise ValueError("Icon root must be absolute")

        for root in (self.state, self.icons):
            for path in (root, *root.parents):
                if path.is_symlink():
                    raise ValueError(
                        f"Unsafe path: {path}"
                    )

        self.path = self.state / "asset-manifest.json"

    def validate(self, owned):
        if not isinstance(owned, dict):
            raise ValueError("Invalid ownership records")

        allowed = {
            name
            for names in ASSET_GROUPS.values()
            for name in names
        }

        for name, digest in owned.items():
            if name not in allowed:
                raise ValueError(
                    f"Unknown owned asset: {name}"
                )

            if not isinstance(digest, str) or not re.fullmatch(
                r"[0-9a-f]{64}", digest
            ):
                raise ValueError(
                    f"Invalid fingerprint: {name}"
                )

        for group, names in ASSET_GROUPS.items():
            present = [
                name for name in names
                if name in owned
            ]

            if present and len(present) != len(names):
                raise ValueError(
                    f"Incomplete asset group: {group}"
                )

        return dict(owned)

    def load(self):
        if self.path.is_symlink():
            raise ValueError("Unsafe asset manifest")

        if not self.path.exists():
            return {}

        if not self.path.is_file():
            raise ValueError("Invalid asset manifest")

        record = json.loads(
            self.path.read_text()
        )

        if not isinstance(record, dict):
            raise ValueError("Invalid manifest schema")

        if record.get("version") != 1:
            raise ValueError(
                "Unsupported asset manifest version"
            )

        if record.get("icons") != str(self.icons):
            raise ValueError(
                "Asset destination mismatch"
            )

        return self.validate(record.get("owned"))

    def save(self, owned):
        owned = self.validate(owned)

        if self.path.is_symlink():
            raise ValueError("Unsafe asset manifest")

        self.state.mkdir(
            parents=True,
            exist_ok=True,
            mode=0o700,
        )

        record = {
            "version": 1,
            "icons": str(self.icons),
            "owned": owned,
        }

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
