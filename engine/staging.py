import os
import subprocess
import tarfile
from pathlib import Path

from .assets import (
    COLLOID_GROUP,
    inspect_asset_tree,
    inspect_colloid_group,
    repair_staged_colloid,
)

from .acquisition import (
    acquire_colloid,
    acquire_bibata,
    load_sources,
    verify_archive,
)

from .paths import PROJECT


BIBATA = "Bibata-Modern-Ice"


def stage_colloid(source, workspace):
    source = Path(source).resolve(strict=True)
    workspace = Path(workspace).resolve(strict=True)

    destination = workspace / "colloid-stage"
    destination.mkdir()

    home = workspace / "isolated-home"
    config = workspace / "isolated-config"
    data = workspace / "isolated-data"

    for directory in (home, config, data):
        directory.mkdir()

    environment = os.environ.copy()

    environment.update({
        "HOME": str(home),
        "XDG_CONFIG_HOME": str(config),
        "XDG_DATA_HOME": str(data),
    })

    subprocess.run(
        [
            "bash",
            str(source / "install.sh"),
            "-d", str(destination),
            "-s", "nord",
        ],
        cwd=source,
        env=environment,
        check=True,
        timeout=300,
    )

    actual = {
        path.name for path in destination.iterdir()
    }

    if actual != set(COLLOID_GROUP):
        raise ValueError(
            f"Unexpected Colloid assets: {actual}"
        )

    repaired = repair_staged_colloid(destination)

    print(f"Known upstream defect repaired: {repaired}")

    inspect_colloid_group(destination)

    return destination


def stage_bibata(archive, workspace, project=PROJECT):
    source = load_sources(project)["cursor"]

    verify_archive(
        archive,
        source["sha256"],
        source["size"],
    )

    destination = Path(workspace) / "bibata-stage"
    destination.mkdir()

    with tarfile.open(archive, "r:xz") as bundle:
        members = bundle.getmembers()

        if len(members) > 1000:
            raise ValueError("Too many archive entries")

        total = sum(
            member.size for member in members
            if member.isfile()
        )

        if total > 128 * 1024**2:
            raise ValueError("Archive exceeds size limit")

        for member in members:
            path = Path(member.name)

            if (
                path.is_absolute()
                or ".." in path.parts
                or not path.parts
                or path.parts[0] != BIBATA
            ):
                raise ValueError(
                    f"Unexpected archive path: {member.name}"
                )

            if not (
                member.isfile()
                or member.isdir()
                or member.issym()
            ):
                raise ValueError(
                    f"Unsupported archive entry: {member.name}"
                )

        bundle.extractall(
            destination,
            members=members,
            filter="data",
        )

    theme = destination / BIBATA

    inspect_asset_tree(theme)

    return destination


def prepare_assets(workspace, project=PROJECT):
    workspace = Path(workspace).resolve(strict=True)

    colloid_source = acquire_colloid(
        workspace, project
    )

    bibata_archive = acquire_bibata(
        workspace, project
    )

    colloid = stage_colloid(
        colloid_source, workspace
    )

    bibata = stage_bibata(
        bibata_archive, workspace, project
    )

    return {
        **{
            name: colloid / name
            for name in COLLOID_GROUP
        },
        BIBATA: bibata / BIBATA,
    }
