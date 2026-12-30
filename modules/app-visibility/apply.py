#!/usr/bin/env python3

from pathlib import Path
import os
import re

root = Path(__file__).resolve().parents[2]
profile = root / "profiles/hidden-apps.txt"

data_home = Path(
    os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")
)

destination = data_home / "applications"
destination.mkdir(parents=True, exist_ok=True)

marker = "# Managed by Beyond the Horizon"

for entry in profile.read_text().splitlines():
    entry = entry.strip()

    if not entry or entry.startswith("#"):
        continue

    if Path(entry).name != entry or not entry.endswith(".desktop"):
        print("SKIPPED invalid entry:", entry)
        continue

    target = destination / entry

    if target.exists():
        if marker not in target.read_text():
            print("SKIPPED existing user override:", entry)
            continue

    source = Path("/usr/share/applications") / entry

    if not source.is_file():
        print("SKIPPED missing application:", entry)
        continue

    content = source.read_text()

    start = content.find("[Desktop Entry]")
    if start < 0:
        continue

    end = content.find("\n[", start + 1)
    if end < 0:
        end = len(content)

    section = content[start:end]
    section = re.sub(
        r"(?m)^NoDisplay=.*\n?",
        "",
        section
    )

    section = section.replace(
        "[Desktop Entry]",
        "[Desktop Entry]\nNoDisplay=true",
        1
    )

    content = content[:start] + section + content[end:]

    target.write_text(marker + "\n" + content)
    print("HIDDEN:", entry)

print("\nApplication visibility profile applied.")
