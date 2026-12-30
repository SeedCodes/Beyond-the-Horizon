#!/usr/bin/env python3

from integrate import BACKUP, MANIFEST, TARGETS
import json
import shutil


def main():
    if not MANIFEST.exists():
        raise SystemExit("No integration backup found.")

    manifest = json.loads(MANIFEST.read_text())
    originals = manifest["originals"]

    for name, target in TARGETS.items():
        if target.is_symlink():
            raise SystemExit(f"Refusing symbolic link: {target}")

        if originals[name]["existed"]:
            if not (BACKUP / name).is_file():
                raise SystemExit(f"Missing backup: {name}")

    for name, target in TARGETS.items():
        if originals[name]["existed"]:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(BACKUP / name, target)
        else:
            target.unlink(missing_ok=True)

        print(f"RESTORED: {name}")

    MANIFEST.unlink()

    print("Original COSMIC integration restored.")
    print("Log out and back in to refresh the dock applet.")


if __name__ == "__main__":
    main()
