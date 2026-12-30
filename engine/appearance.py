import json
from pathlib import Path

from .paths import PROJECT, DATA
from .planner import FileOperation


BUNDLE = "com.system76.CosmicThemeBundle.beyond-the-horizon-2"
WALLPAPER = "Milky Way Over a Moonlit Alpine Lake.png"

ACTIVE = {
    "Theme": "com.system76.CosmicTheme.Dark",
    "Builder": "com.system76.CosmicTheme.Dark.Builder",
    "Background": "com.system76.CosmicBackground.Dark",
}


def add_appearance(plan, project=PROJECT, data_root=DATA):
    project = Path(project)
    data_root = Path(data_root)

    if not data_root.is_absolute():
        raise ValueError("Data root must be absolute")

    source = project / "modules/appearance/config"

    wallpaper_relative = (
        Path("beyond-the-horizon/wallpapers") / WALLPAPER
    )

    wallpaper_path = data_root / wallpaper_relative

    wallpaper = (
        project / "assets/wallpapers" / WALLPAPER
    )

    plan.add(FileOperation(
        module="appearance",
        root="data",
        relative=str(wallpaper_relative),
        data=wallpaper.read_bytes(),
    ))

    for component in (
        "Theme", "Builder", "Background", "Package"
    ):
        directory = source / f"{BUNDLE}.{component}"

        if not directory.is_dir():
            raise FileNotFoundError(directory)

        for path in sorted(directory.rglob("*")):
            if path.is_symlink():
                raise ValueError(f"Unsafe source: {path}")

            if not path.is_file():
                continue

            relative = path.relative_to(directory)
            data = path.read_bytes()

            if component == "Background" and path.name == "base":
                token = b'"@WALLPAPER_PATH@"'

                if data.count(token) != 1:
                    raise ValueError("Invalid wallpaper template")

                data = data.replace(
                    token,
                    json.dumps(
                        str(wallpaper_path),
                        ensure_ascii=False
                    ).encode(),
                )

            if b"@WALLPAPER_PATH@" in data:
                raise ValueError("Unresolved wallpaper path")

            # Preserve reusable theme bundle.
            plan.add(FileOperation(
                module="appearance",
                root="config",
                relative=str(
                    Path("cosmic")
                    / directory.name
                    / relative
                ),
                data=data,
            ))

            # Install active dark configuration.
            if component in ACTIVE:
                destination = (
                    Path("cosmic")
                    / ACTIVE[component]
                    / relative
                )

                plan.add(FileOperation(
                    module="appearance",
                    root="config",
                    relative=str(destination),
                    data=data,
                ))

                # COSMIC also stores an active all-output wallpaper.
                if component == "Background" and path.name == "base":
                    plan.add(FileOperation(
                        module="appearance",
                        root="config",
                        relative=str(
                            destination.with_name("all")
                        ),
                        data=data,
                    ))
