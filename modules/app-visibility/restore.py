#!/usr/bin/env python3

from pathlib import Path
import os

directory = Path(
    os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")
) / "applications"

marker = "# Managed by Beyond the Horizon\n"

for path in directory.glob("*.desktop"):
    if path.read_text().startswith(marker):
        path.unlink()
        print("RESTORED:", path.name)

print("\nApplication visibility restored.")
