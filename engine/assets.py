import hashlib
import os
import stat
from pathlib import Path


def inspect_asset_tree(directory, siblings=()):
    directory = Path(directory)

    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("Invalid asset directory")

    directory = directory.resolve()
    allowed = [directory]

    for name in siblings:
        if not name or Path(name).name != name or name in (".", ".."):
            raise ValueError("Invalid sibling name")

        sibling = directory.parent / name

        if sibling.is_symlink() or not sibling.is_dir():
            raise ValueError(f"Invalid sibling: {name}")

        allowed.append(sibling.resolve())

    counts = {
        "files": 0,
        "links": 0,
        "directories": 0,
        "bytes": 0,
    }

    digest = hashlib.sha256()

    def record(*values):
        for value in values:
            data = str(value).encode(
                "utf-8", errors="surrogateescape"
            )
            digest.update(len(data).to_bytes(8, "big"))
            digest.update(data)

    for path in sorted(directory.rglob("*")):
        relative = path.relative_to(directory)
        mode = path.lstat().st_mode

        if stat.S_ISLNK(mode):
            target = os.readlink(path)

            if Path(target).is_absolute():
                raise ValueError(
                    f"Absolute symbolic link: {relative}"
                )

            try:
                resolved = path.resolve(strict=True)
            except (OSError, RuntimeError) as exc:
                raise ValueError(
                    f"Broken or cyclic link: {relative}"
                ) from exc

            if not any(
                resolved.is_relative_to(root)
                for root in allowed
            ):
                raise ValueError(
                    f"External symbolic link: {relative}"
                )

            counts["links"] += 1
            record("link", relative, target)

        elif stat.S_ISREG(mode):
            content = path.read_bytes()

            counts["files"] += 1
            counts["bytes"] += len(content)

            record(
                "file",
                relative,
                stat.S_IMODE(mode),
                hashlib.sha256(content).hexdigest(),
            )

        elif stat.S_ISDIR(mode):
            counts["directories"] += 1
            record(
                "directory",
                relative,
                stat.S_IMODE(mode),
            )

        else:
            raise ValueError(
                f"Unsupported asset entry: {relative}"
            )

    if not (directory / "index.theme").is_file():
        raise ValueError("Missing theme metadata")

    return {
        **counts,
        "sha256": digest.hexdigest(),
    }


COLLOID_GROUP = (
    "Colloid-Nord",
    "Colloid-Nord-Dark",
    "Colloid-Nord-Light",
)


def repair_staged_colloid(directory):
    directory = Path(directory)

    theme = directory / "Colloid-Nord-Light"

    if theme.is_symlink() or not theme.is_dir():
        raise ValueError("Invalid staged Colloid theme")

    alias = theme / "apps/scalable/kerry.svg"

    if any(
        parent.is_symlink()
        for parent in (alias.parent, alias.parent.parent)
    ):
        raise ValueError("Unsafe alias parent")

    if not os.path.lexists(alias):
        return False

    if not alias.is_symlink():
        raise ValueError("Unexpected kerry.svg entry")

    if os.readlink(alias) != "search.svg":
        raise ValueError("Unexpected kerry.svg target")

    if alias.exists():
        return False

    alias.unlink()
    return True


def inspect_colloid_group(directory):
    directory = Path(directory)

    return {
        name: inspect_asset_tree(
            directory / name,
            siblings=tuple(
                sibling for sibling in COLLOID_GROUP
                if sibling != name
            ),
        )
        for name in COLLOID_GROUP
    }
