"""Native COSMIC dock favorites integration."""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path


class DockFavorites:
    def __init__(self, path: Path | None = None):
        config = Path(
            os.environ.get("XDG_CONFIG_HOME")
            or Path.home() / ".config"
        )
        self.path = path or (
            config / "cosmic/com.system76.CosmicAppList/v1/favorites"
        )

    def read(self) -> list[str]:
        raw = self.path.read_text(encoding="utf-8")
        normalized = re.sub(r",(\s*\]\s*)$", r"\1", raw)
        favorites = json.loads(normalized)

        if not isinstance(favorites, list) or not all(
            isinstance(item, str) for item in favorites
        ):
            raise ValueError("Invalid COSMIC favorites configuration")

        return favorites

    @staticmethod
    def normalize(app_id: str) -> str:
        app_id = app_id.removesuffix(".desktop")
        if not app_id or "/" in app_id or "\n" in app_id:
            raise ValueError("Invalid desktop application ID")
        return app_id

    def is_pinned(self, app_id: str) -> bool:
        return self.normalize(app_id) in self.read()

    def pin(self, app_id: str) -> bool:
        app_id = self.normalize(app_id)
        favorites = self.read()

        if app_id in favorites:
            return False

        favorites.append(app_id)
        self._write(favorites)
        return True

    def unpin(self, app_id: str) -> bool:
        app_id = self.normalize(app_id)
        favorites = self.read()

        if app_id not in favorites:
            return False

        self._write([
            item for item in favorites if item != app_id
        ])
        return True

    def _write(self, favorites: list[str]) -> None:
        content = "[\n" + "".join(
            f"    {json.dumps(item, ensure_ascii=False)},\n"
            for item in favorites
        ) + "]\n"

        temp = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.path.parent,
                delete=False,
            ) as file:
                temp = Path(file.name)
                file.write(content)
                file.flush()
                os.fsync(file.fileno())

            os.chmod(temp, self.path.stat().st_mode & 0o777)
            os.replace(temp, self.path)
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)
