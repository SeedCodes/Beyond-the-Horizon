import os
import shutil

from .asset_journal import AssetJournal
from .asset_ownership import (
    ASSET_GROUPS,
    plan_asset_group,
)
from .filesystem import rename_noreplace
from .locking import operation_lock


def uninstall_asset_group(group, state=None, icons=None):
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

        if group not in ASSET_GROUPS:
            raise ValueError("Unknown asset group")

        previous = manifest.load()
        names = ASSET_GROUPS[group]

        if not any(name in previous for name in names):
            return "not-owned"

        decision = plan_asset_group(
            icons, group, previous
        )

        if decision["action"] != "reuse-managed":
            raise RuntimeError(
                "Asset ownership verification failed"
            )

        quarantine = icons / ".bth-asset-pending"

        if os.path.lexists(quarantine):
            raise RuntimeError(
                "Existing asset staging directory"
            )

        intended = {
            name: digest
            for name, digest in previous.items()
            if name not in names
        }

        quarantine.mkdir(mode=0o700)

        try:
            journal.begin(
                "uninstall",
                group,
                previous,
                intended,
            )

        except BaseException:
            if not os.path.lexists(journal.path):
                quarantine.rmdir()

            raise

        for name in names:
            rename_noreplace(
                icons / name,
                quarantine / name,
            )

        verified = plan_asset_group(
            quarantine,
            group,
            previous,
        )

        if verified["action"] != "reuse-managed":
            raise RuntimeError(
                "Quarantine verification failed"
            )

        manifest.save(intended)

        shutil.rmtree(quarantine)

        journal.finish()

        return "uninstalled"
