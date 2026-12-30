#!/usr/bin/env python3

import json
import os
import re
import shutil
from pathlib import Path

HOME = Path.home()
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config"))
DATA = Path(os.environ.get("XDG_DATA_HOME", HOME / ".local/share"))
STATE = Path(os.environ.get("XDG_STATE_HOME", HOME / ".local/state"))

ROOT = Path(__file__).resolve().parent
LAUNCH = ROOT / "launch.sh"

BACKUP = STATE / "beyond-the-horizon/horizon-integration"
MANIFEST = BACKUP / "manifest.json"

DESKTOP = "com.system76.CosmicAppLibrary.desktop"
SHORTCUT = "cosmic/com.system76.CosmicSettings.Shortcuts/v1/system_actions"

TARGETS = {
    "system_actions": CONFIG / SHORTCUT,
    DESKTOP: DATA / "applications" / DESKTOP,
}

DEFAULTS = {
    "system_actions": Path("/usr/share") / SHORTCUT,
    DESKTOP: Path("/usr/share/applications") / DESKTOP,
}


def main():
    if not LAUNCH.is_file() or not os.access(LAUNCH, os.X_OK):
        raise SystemExit("Horizon launch script missing or not executable")

    command = json.dumps(str(LAUNCH))
    prepared = {}

    for name, target in TARGETS.items():
        if target.is_symlink():
            raise SystemExit(f"Refusing symbolic link: {target}")

        source = target if target.exists() else DEFAULTS[name]
        text = source.read_text()

        pattern = (
            r'(?m)^(\s*AppLibrary:\s*)"[^"]*"'
            if name == "system_actions"
            else r'(?m)^(Exec=)[^\n]*'
        )

        text, count = re.subn(
            pattern,
            lambda m: m.group(1) + command,
            text
        )

        if count != 1:
            raise SystemExit(f"Unexpected configuration: {source}")

        prepared[name] = text

    BACKUP.mkdir(parents=True, exist_ok=True)

    if not MANIFEST.exists():
        originals = {}

        for name, target in TARGETS.items():
            originals[name] = {"existed": target.exists()}

            if target.exists():
                shutil.copy2(target, BACKUP / name)

        MANIFEST.write_text(json.dumps({
            "version": 1,
            "originals": originals
        }, indent=2) + "\n")

    manifest = json.loads(MANIFEST.read_text())

    for name in TARGETS:
        original = manifest["originals"][name]
        if original["existed"] and not (BACKUP / name).is_file():
            raise SystemExit(f"Missing rollback backup: {name}")

    for name, target in TARGETS.items():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(prepared[name])
        print(f"PASS: {name}")

    print("Horizon integration applied.")
    print("Log out and back in to refresh the dock applet.")


if __name__ == "__main__":
    main()
