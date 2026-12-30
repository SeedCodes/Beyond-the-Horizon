import os
from pathlib import Path

from .assets import (
    COLLOID_GROUP,
    inspect_asset_tree,
    inspect_colloid_group,
)


ASSET_GROUPS = {
    "colloid": COLLOID_GROUP,
    "bibata": ("Bibata-Modern-Ice",),
}


def plan_asset_group(icons, group, owned=None):
    icons = Path(icons)
    owned = {} if owned is None else owned

    if group not in ASSET_GROUPS:
        raise ValueError("Unknown asset group")

    if icons.is_symlink():
        raise ValueError("Unsafe icon directory")

    names = ASSET_GROUPS[group]

    present = [
        name for name in names
        if os.path.lexists(icons / name)
    ]

    managed = [
        name for name in names
        if name in owned
    ]

    if managed and len(managed) != len(names):
        raise ValueError(
            f"Incomplete ownership records: {group}"
        )

    if not present:
        if managed:
            raise ValueError(
                f"Managed assets missing: {group}"
            )

        return {
            "group": group,
            "action": "install",
            "themes": list(names),
        }

    if len(present) != len(names):
        raise ValueError(
            f"Partial asset group: {group}"
        )

    if group == "colloid":
        fingerprints = inspect_colloid_group(icons)
    else:
        fingerprints = {
            names[0]: inspect_asset_tree(
                icons / names[0]
            )
        }

    if managed:
        for name in names:
            if (
                fingerprints[name]["sha256"]
                != owned[name]
            ):
                raise ValueError(
                    f"Managed asset modified: {name}"
                )

    return {
        "group": group,
        "action": (
            "reuse-managed"
            if managed
            else "reuse-unmanaged"
        ),
        "themes": list(names),
        "fingerprints": fingerprints,
    }
