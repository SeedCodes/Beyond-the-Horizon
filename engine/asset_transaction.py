import os
import shutil
from pathlib import Path

from .asset_journal import AssetJournal
from .asset_ownership import (
    ASSET_GROUPS,
    plan_asset_group,
)
from .filesystem import rename_noreplace
from .locking import operation_lock


def install_asset_group(group, staged, state=None, icons=None):
    journal = AssetJournal(state, icons)

    manifest = journal.manifest
    icons = manifest.icons

    with operation_lock(manifest.state):

        if os.path.lexists(manifest.state / "pending"):
            raise RuntimeError(
                "Unfinished file transaction"
            )

        if journal.load() is not None:
            raise RuntimeError(
                "Unfinished asset transaction"
            )

        previous = manifest.load()

        decision = plan_asset_group(
            icons, group, previous
        )

        if decision["action"] != "install":
            return decision["action"]

        names = ASSET_GROUPS[group]

        icons.mkdir(parents=True, exist_ok=True)

        prepared = icons / ".bth-asset-pending"

        if os.path.lexists(prepared):
            raise RuntimeError(
                "Existing asset staging directory"
            )

        prepared.mkdir(mode=0o700)

        try:
            for name in names:
                source = Path(staged[name])

                if source.is_symlink() or not source.is_dir():
                    raise ValueError(
                        f"Invalid staged asset: {name}"
                    )

                shutil.copytree(
                    source,
                    prepared / name,
                    symlinks=True,
                    copy_function=shutil.copy2,
                )

            validation = plan_asset_group(
                prepared, group
            )

            fingerprints = {
                name: details["sha256"]
                for name, details
                in validation["fingerprints"].items()
            }

            intended = {
                **previous,
                **fingerprints,
            }

            journal.begin(
                "install",
                group,
                previous,
                intended,
            )

        except BaseException:
            if not os.path.lexists(journal.path):
                shutil.rmtree(prepared)

            raise

        # Preserve the journal and staging directory
        # if publication or verification fails.
        for name in names:
            rename_noreplace(
                prepared / name,
                icons / name,
            )

        verified = plan_asset_group(
            icons,
            group,
            intended,
        )

        if verified["action"] != "reuse-managed":
            raise RuntimeError(
                "Post-install validation failed"
            )

        manifest.save(intended)

        prepared.rmdir()

        journal.finish()

        return "installed"
