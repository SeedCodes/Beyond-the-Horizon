import os
import shutil
import tempfile

from .asset_journal import AssetJournal
from .asset_ownership import (
    ASSET_GROUPS,
    plan_asset_group,
)
from .filesystem import (
    rename_noreplace,
    require_directory_identity,
)
from .locking import operation_lock


def recover_assets(state=None, icons=None):
    journal = AssetJournal(state, icons)
    manifest = journal.manifest
    icons = manifest.icons

    with operation_lock(manifest.state):

        if os.path.lexists(manifest.state / "pending"):
            raise RuntimeError(
                "Unfinished file transaction"
            )

        record = journal.load()

        if record is None:
            return "nothing-to-recover"

        if record["operation"] == "uninstall":
            return recover_removal(journal, record)

        group = record["group"]
        previous = record["previous"]
        intended = record["intended"]
        names = ASSET_GROUPS[group]

        current = manifest.load()

        if current not in (previous, intended):
            raise RuntimeError(
                "Ownership changed during interruption"
            )

        prepared = icons / ".bth-asset-pending"

        if prepared.is_symlink():
            raise ValueError("Unsafe staging directory")

        if prepared.exists():
            require_directory_identity(
                prepared,
                record["identities"]["workspace"],
            )

            if not prepared.is_dir():
                raise ValueError("Invalid staging directory")

            unexpected = {
                path.name for path in prepared.iterdir()
            } - set(names)

            if unexpected:
                raise RuntimeError(
                    "Unexpected staged entries"
                )

        remaining = []

        # Inspect every destination before resuming.
        for name in names:
            source = prepared / name
            target = icons / name

            source_exists = os.path.lexists(source)
            target_exists = os.path.lexists(target)

            if source_exists and target_exists:
                raise RuntimeError(
                    f"Destination conflict: {name}"
                )

            if not source_exists and not target_exists:
                raise RuntimeError(
                    f"Missing recovery asset: {name}"
                )

            path = source if source_exists else target

            if path.is_symlink() or not path.is_dir():
                raise ValueError(
                    f"Unsafe recovery asset: {name}"
                )

            require_directory_identity(
                path,
                record["identities"][name],
            )

            if source_exists:
                remaining.append(name)

        if current == intended and remaining:
            raise RuntimeError(
                "Committed installation is incomplete"
            )

        # Reconstruct the complete group before publication.
        # Cross-theme symbolic links require sibling directories.
        with tempfile.TemporaryDirectory(
            prefix="bth-recovery-check-"
        ) as temporary:

            from pathlib import Path

            verification = Path(temporary)

            for name in names:
                source = (
                    prepared / name
                    if name in remaining
                    else icons / name
                )

                shutil.copytree(
                    source,
                    verification / name,
                    symlinks=True,
                    copy_function=shutil.copy2,
                )

            checked = plan_asset_group(
                verification,
                group,
                intended,
            )

            if checked["action"] != "reuse-managed":
                raise RuntimeError(
                    "Recovery integrity verification failed"
                )

        for name in remaining:
            rename_noreplace(
                prepared / name,
                icons / name,
            )

        verified = plan_asset_group(
            icons, group, intended
        )

        if verified["action"] != "reuse-managed":
            raise RuntimeError(
                "Recovered assets failed validation"
            )

        manifest.save(intended)

        if prepared.exists():
            prepared.rmdir()

        journal.finish()

        return "installation-recovered"


def recover_removal(journal, record):
    from pathlib import Path

    manifest = journal.manifest
    icons = manifest.icons

    group = record["group"]
    names = ASSET_GROUPS[group]

    previous = record["previous"]
    intended = record["intended"]

    current = manifest.load()

    if current not in (previous, intended):
        raise RuntimeError(
            "Ownership changed during interruption"
        )

    quarantine = icons / ".bth-asset-pending"

    if quarantine.is_symlink():
        raise ValueError("Unsafe quarantine directory")

    if quarantine.exists():
        require_directory_identity(
            quarantine,
            record["identities"]["workspace"],
        )

        if not quarantine.is_dir():
            raise ValueError("Invalid quarantine directory")

        unexpected = {
            path.name for path in quarantine.iterdir()
        } - set(names)

        if unexpected:
            raise RuntimeError(
                "Unexpected quarantine entries"
            )

    # Ownership was already committed.
    # Never touch newly created live destinations.
    if current == intended:
        if quarantine.exists():
            for child in quarantine.iterdir():
                require_directory_identity(
                    child,
                    record["identities"][child.name],
                )

            shutil.rmtree(quarantine)

        journal.finish()

        return "removal-recovered"

    if not quarantine.is_dir():
        raise RuntimeError("Missing quarantine directory")

    remaining = []

    for name in names:
        live = icons / name
        retired = quarantine / name

        live_exists = os.path.lexists(live)
        retired_exists = os.path.lexists(retired)

        if live_exists == retired_exists:
            raise RuntimeError(
                f"Ambiguous removal state: {name}"
            )

        source = live if live_exists else retired

        if source.is_symlink() or not source.is_dir():
            raise ValueError(
                f"Unsafe removal asset: {name}"
            )

        require_directory_identity(
            source,
            record["identities"][name],
        )

        if live_exists:
            remaining.append(name)

    # Validate the complete group before moving anything.
    with tempfile.TemporaryDirectory(
        prefix="bth-removal-check-"
    ) as temporary:

        verification = Path(temporary)

        for name in names:
            source = (
                icons / name
                if name in remaining
                else quarantine / name
            )

            shutil.copytree(
                source,
                verification / name,
                symlinks=True,
                copy_function=shutil.copy2,
            )

        checked = plan_asset_group(
            verification,
            group,
            previous,
        )

        if checked["action"] != "reuse-managed":
            raise RuntimeError(
                "Removal integrity verification failed"
            )

    for name in remaining:
        rename_noreplace(
            icons / name,
            quarantine / name,
        )

    checked = plan_asset_group(
        quarantine,
        group,
        previous,
    )

    if checked["action"] != "reuse-managed":
        raise RuntimeError(
            "Quarantine verification failed"
        )

    manifest.save(intended)

    shutil.rmtree(quarantine)

    journal.finish()

    return "removal-recovered"
