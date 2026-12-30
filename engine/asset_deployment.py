import os
import shutil
import tempfile
from pathlib import Path

from .asset_ownership import (
    ASSET_GROUPS,
    plan_asset_group,
)


def deploy_asset_group(icons, group, staged, owned=None):
    icons = Path(icons)
    owned = dict(owned or {})

    if not icons.is_absolute():
        raise ValueError("Icon root must be absolute")

    for path in (icons, *icons.parents):
        if path.is_symlink():
            raise ValueError(f"Unsafe destination: {path}")

    decision = plan_asset_group(
        icons, group, owned
    )

    if decision["action"] != "install":
        return {
            "action": decision["action"],
            "owned": owned,
        }

    names = ASSET_GROUPS[group]

    for name in names:
        if name not in staged:
            raise ValueError(
                f"Missing staged asset: {name}"
            )

        source = Path(staged[name])

        if source.is_symlink() or not source.is_dir():
            raise ValueError(
                f"Invalid staged asset: {name}"
            )

    icons.mkdir(parents=True, exist_ok=True)

    published = []

    with tempfile.TemporaryDirectory(
        prefix=".bth-assets-",
        dir=icons,
    ) as temporary:

        prepared = Path(temporary)

        for name in names:
            shutil.copytree(
                staged[name],
                prepared / name,
                symlinks=True,
                copy_function=shutil.copy2,
            )

        validation = plan_asset_group(
            prepared, group
        )

        fingerprints = {
            name: result["sha256"]
            for name, result
            in validation["fingerprints"].items()
        }

        try:
            for name in names:
                target = icons / name

                if os.path.lexists(target):
                    raise FileExistsError(target)

                (prepared / name).rename(target)
                published.append(target)

            verified = plan_asset_group(
                icons,
                group,
                fingerprints,
            )

            if verified["action"] != "reuse-managed":
                raise RuntimeError(
                    "Post-install validation failed"
                )

        except BaseException:
            for target in reversed(published):
                target.rename(prepared / target.name)

            raise

    owned.update(fingerprints)

    return {
        "action": "installed",
        "owned": owned,
    }
