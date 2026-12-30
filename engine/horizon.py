import json
import re
from pathlib import Path

from .paths import PROJECT, TARGET_ROOTS
from .planner import FileOperation
from .backup import BackupStore


DESKTOP = "com.system76.CosmicAppLibrary.desktop"
SHORTCUT = (
    "cosmic/com.system76.CosmicSettings."
    "Shortcuts/v1/system_actions"
)
RUNTIME = "beyond-the-horizon/horizon"


def add_file(plan, module, root, relative, data, mode=0o644):
    if isinstance(data, str):
        data = data.encode()

    plan.add(FileOperation(
        module, root, str(relative), data, mode
    ))


def read_target(store, root, relative, fallback):
    target = store.target(root, relative)
    source = target if target.exists() else fallback

    if not source.is_file():
        raise FileNotFoundError(source)

    return source.read_text()


def desktop_field(text, key, value):
    match = re.search(
        r"(?m)^\[Desktop Entry\]\s*$", text
    )

    if not match:
        raise ValueError("Missing Desktop Entry section")

    start = match.end()
    next_section = re.search(
        r"(?m)^\[", text[start:]
    )

    end = (
        start + next_section.start()
        if next_section else len(text)
    )

    section = text[start:end]

    pattern = rf"(?m)^{re.escape(key)}=.*$"

    section, count = re.subn(
        pattern,
        lambda _: f"{key}={value}",
        section,
    )

    if count > 1:
        raise ValueError(f"Duplicate desktop field: {key}")

    if count == 0:
        section = f"\n{key}={value}\n" + section.lstrip("\n")

    return text[:start] + section + text[end:]


def add_horizon(
    plan,
    project=PROJECT,
    roots=None,
    system_share=Path("/usr/share"),
):
    project = Path(project)
    roots = dict(roots or TARGET_ROOTS)

    store = BackupStore(roots=roots)

    source = project / "modules/horizon"
    runtime = Path(roots["data"]) / RUNTIME

    for name in ("launch.sh", "entrypoint.py"):
        path = source / name

        if path.is_symlink():
            raise ValueError(f"Unsafe source: {path}")

        add_file(
            plan, "horizon", "data",
            f"{RUNTIME}/{name}",
            path.read_bytes(),
            0o755 if name.endswith(".sh") else 0o644,
        )

    package = source / "source/src/linxpad"

    for path in sorted(package.rglob("*")):
        relative = path.relative_to(package)

        if path.is_symlink():
            raise ValueError(f"Unsafe source: {path}")

        if not path.is_file():
            continue

        if "__pycache__" in relative.parts:
            continue

        if path.suffix in (".pyc", ".pyo"):
            continue

        add_file(
            plan, "horizon", "data",
            Path(RUNTIME) / "source/src/linxpad" / relative,
            path.read_bytes(),
        )

    settings = source / "settings.conf"

    add_file(
        plan, "horizon", "config",
        "linxpad/settings.conf",
        settings.read_bytes(),
    )

    license_path = source / "source/LICENSE"

    add_file(
        plan, "horizon", "data",
        f"{RUNTIME}/LICENSE",
        license_path.read_bytes(),
    )

    wrapper = """#!/bin/sh
set -eu
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
exec "$DATA/beyond-the-horizon/horizon/launch.sh" "$@"
"""

    add_file(
        plan, "horizon", "home",
        ".local/bin/horizon",
        wrapper, 0o755,
    )

    launch = Path(roots["home"]) / ".local/bin/horizon"

    if any(c in str(launch) for c in "\n\r%`$\\\""):
        raise ValueError("Unsupported launcher path")

    command = json.dumps(str(launch))

    desktop = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Horizon\n"
        f"Exec={command}\n"
        "Icon=horizon-launcher\n"
        "NoDisplay=true\n"
        "Terminal=false\n"
    )

    add_file(
        plan, "horizon", "data",
        "applications/linxpad.desktop", desktop,
    )

    shortcuts = read_target(
        store, "config", SHORTCUT,
        Path(system_share) / SHORTCUT,
    )

    shortcuts, count = re.subn(
        r'(?m)^(\s*AppLibrary:\s*)"[^"]*"',
        lambda m: m.group(1) + command,
        shortcuts,
    )

    if count != 1:
        raise ValueError("Unexpected AppLibrary configuration")

    add_file(
        plan, "horizon-integration", "config",
        SHORTCUT, shortcuts,
    )

    relative = f"applications/{DESKTOP}"

    desktop = read_target(
        store, "data", relative,
        Path(system_share) / relative,
    )

    desktop = desktop_field(desktop, "Exec", command)
    desktop = desktop_field(
        desktop, "Icon", "horizon-launcher"
    )

    add_file(
        plan, "horizon-integration", "data",
        relative, desktop,
    )

    icon = (
        project / "modules/dock/assets/"
        "horizon-launcher.svg"
    )

    add_file(
        plan, "horizon-integration", "data",
        "icons/hicolor/scalable/apps/horizon-launcher.svg",
        icon.read_bytes(),
    )
