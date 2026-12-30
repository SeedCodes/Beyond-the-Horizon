import json
import re
from pathlib import Path

from .paths import PROJECT, TARGET_ROOTS
from .planner import FileOperation
from .backup import BackupStore
from .horizon import desktop_field


FAVORITES = (
    "cosmic/com.system76.CosmicAppList/v1/favorites"
)


def application_exists(entry, roots, system_share):
    if not entry.endswith(".desktop"):
        entry += ".desktop"

    if Path(entry).name != entry:
        return False

    for base in (
        Path(roots["data"]),
        Path(system_share),
    ):
        target = base / "applications" / entry

        if target.is_file():
            text = target.read_text()

            if re.search(r"(?mi)^Hidden=true\s*$", text):
                return False

            return True

    return False


def add_favorites(
    plan, project=PROJECT,
    roots=None, system_share=Path("/usr/share"),
):
    roots = dict(roots or TARGET_ROOTS)

    source = (
        Path(project) / "modules/dock/config"
        / "com.system76.CosmicAppList/v1/favorites"
    )

    text = source.read_text()

    entries = json.loads(
        re.sub(r",\s*]", "]", text)
    )

    if not isinstance(entries, list):
        raise ValueError("Invalid favorites profile")

    available = []

    for entry in entries:
        if not isinstance(entry, str):
            raise ValueError("Invalid application ID")

        if application_exists(
            entry, roots, system_share
        ):
            if entry not in available:
                available.append(entry)
        else:
            print(f"SKIP unavailable favorite: {entry}")

    content = "[\n"

    for entry in available:
        content += f"    {json.dumps(entry)},\n"

    content += "]\n"

    plan.add(FileOperation(
        "dock-favorites", "config",
        FAVORITES, content.encode(),
    ))


def add_visibility(
    plan, project=PROJECT,
    roots=None, system_share=Path("/usr/share"),
):
    roots = dict(roots or TARGET_ROOTS)
    store = BackupStore(roots=roots)

    profile = (
        Path(project) / "profiles/hidden-apps.txt"
    )

    for entry in profile.read_text().splitlines():
        entry = entry.strip()

        if not entry or entry.startswith("#"):
            continue

        if (
            Path(entry).name != entry
            or not entry.endswith(".desktop")
        ):
            raise ValueError(f"Invalid desktop ID: {entry}")

        relative = f"applications/{entry}"
        target = store.target("data", relative)

        if target.exists():
            print(f"SKIP existing override: {entry}")
            continue

        source = Path(system_share) / relative

        if not source.is_file():
            print(f"SKIP missing application: {entry}")
            continue

        text = desktop_field(
            source.read_text(),
            "NoDisplay", "true",
        )

        content = (
            "# Managed by Beyond the Horizon\n"
            + text
        )

        plan.add(FileOperation(
            "app-visibility", "data",
            relative, content.encode(),
        ))
