import argparse
import tempfile
import sys
import re
import json
import os
import subprocess
from .coordinator import Coordinator
from .staging import prepare_assets
from pathlib import Path

from .paths import PROJECT, INSTALL_STATE, TARGET_ROOTS
from .installer import build_install_plan
from .backup import BackupStore
from .conflicts import detect_conflicts
from .asset_manifest import AssetManifest
from .asset_ownership import ASSET_GROUPS, plan_asset_group


def dependency_status():
    packages = (
        PROJECT / "dependencies/apt.txt"
    ).read_text().splitlines()

    missing = []

    for package in packages:
        package = package.strip()

        if not package or package.startswith("#"):
            continue

        result = subprocess.run(
            [
                "dpkg-query", "-W",
                "-f=${Status}", package,
            ],
            capture_output=True,
            text=True,
        )

        installed = (
            result.returncode == 0
            and result.stdout == "install ok installed"
        )

        print(
            f"{'OK' if installed else 'MISSING'}: "
            f"{package}"
        )

        if not installed:
            missing.append(package)

    return missing


def status():
    store = BackupStore()
    assets = AssetManifest()

    print(json.dumps({
        "managed_files": len(store.records["files"]),
        "coordinated_operation_pending": os.path.lexists(
            INSTALL_STATE / "operation.json"
        ),
        "managed_assets": assets.load(),
        "file_conflicts": [
            str(path)
            for path in detect_conflicts(store)
        ],
        "file_recovery_pending": os.path.lexists(
            INSTALL_STATE / "pending"
        ),
        "asset_recovery_pending": os.path.lexists(
            INSTALL_STATE / "asset-pending.json"
        ),
        "asset_workspace_present": os.path.lexists(
            assets.icons / ".bth-asset-pending"
        ),
    }, indent=2))


def confirm(message):
    try:
        return input(
            message + " [y/N] "
        ).strip().lower() in ("y", "yes")
    except (EOFError, KeyboardInterrupt):
        return False


def main():
    parser = argparse.ArgumentParser(
        description="Beyond the Horizon installer"
    )

    parser.add_argument(
        "command",
        choices=[
            "dry-run", "status", "dependencies",
            "install", "uninstall", "recover",
        ],
    )

    parser.add_argument("--identity")

    args = parser.parse_args()

    if args.command == "dependencies":
        return 1 if dependency_status() else 0

    if args.command == "status":
        status()
        return 0

    if args.command == "dry-run":
        plan = build_install_plan(
            identity=args.identity
        )

        print("\n===== FILE INSTALLATION PLAN =====")

        for module, count in plan.summary().items():
            print(f"{module}: {count} files")

        print(f"Total: {len(plan.operations)} files")

        print("\n===== ASSET COMPATIBILITY =====")

        manifest = AssetManifest()
        owned = manifest.load()

        blocked = False

        for group in ASSET_GROUPS:
            try:
                decision = plan_asset_group(
                    manifest.icons, group, owned
                )
                print(f"{group}: {decision['action']}")
            except (ValueError, RuntimeError) as error:
                blocked = True
                print(f"{group}: BLOCKED: {error}")

        print("\nDry run complete. No installation performed.")
        return 1 if blocked else 0

    if os.geteuid() == 0:
        parser.error(
            "Run as your normal user, not with sudo."
        )

    coordinator = Coordinator()

    try:
        if args.command == "recover":
            if not confirm(
                "Recover the interrupted operation?"
            ):
                return 1

            print(coordinator.recover())
            return 0

        coordinator.ensure_idle()

        if args.command == "uninstall":
            coordinator.preflight()

            if not confirm(
                "Restore the original managed configuration?"
            ):
                return 1

            count = coordinator.uninstall()
            print(f"Restored {count} managed files.")
            return 0

        plan = build_install_plan(
            identity=args.identity
        )

        owned, decisions = coordinator.preflight(plan)

        print("\\n===== INSTALLATION PLAN =====")

        for module, count in plan.summary().items():
            print(f"{module}: {count} files")

        for group, action in decisions.items():
            print(f"{group}: {action}")

        print(f"Total: {len(plan.operations)} files")
        print("Existing managed originals will be preserved.")
        print("Close applications before installation.")
        print("A logout/login may be required afterward.")

        if not confirm("Apply this desktop configuration?"):
            return 1

        missing = dependency_status()

        if missing:
            if not all(
                re.fullmatch(r"[a-z0-9][a-z0-9+.-]*", p)
                for p in missing
            ):
                raise ValueError("Invalid dependency name")

            print("Missing packages:", " ".join(missing))

            if not confirm(
                "Install missing packages using sudo apt?"
            ):
                return 1

            subprocess.run(
                ["sudo", "apt-get", "update"],
                check=True
            )

            subprocess.run(
                ["sudo", "apt-get", "install", *missing],
                check=True
            )

            if dependency_status():
                raise RuntimeError(
                    "Dependencies remain unavailable"
                )

        with tempfile.TemporaryDirectory(
            prefix="bth-assets-"
        ) as workspace:
            staged = (
                prepare_assets(workspace)
                if "install" in decisions.values()
                else {}
            )

            count = coordinator.install(plan, staged)

        print(f"Installed {count} managed files.")
        print("Log out and log back in to refresh COSMIC.")
        return 0

    except (OSError, ValueError, RuntimeError,
            subprocess.SubprocessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        print(
            "Check ./bth status before retrying.",
            file=sys.stderr
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
