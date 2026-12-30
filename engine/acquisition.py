import hashlib
import subprocess
import tomllib
from pathlib import Path

from .paths import PROJECT


def load_sources(project=PROJECT):
    path = Path(project) / "dependencies/sources.toml"

    with path.open("rb") as stream:
        return tomllib.load(stream)


def run_command(args, **kwargs):
    return subprocess.run(
        args,
        check=True,
        **kwargs,
    )


def verify_archive(path, expected_hash, expected_size):
    path = Path(path)

    if path.is_symlink() or not path.is_file():
        raise ValueError("Invalid archive")

    if path.stat().st_size != expected_size:
        raise ValueError("Archive size mismatch")

    with path.open("rb") as stream:
        digest = hashlib.file_digest(
            stream, "sha256"
        ).hexdigest()

    if digest != expected_hash:
        raise ValueError("Archive checksum mismatch")

    return digest


def acquire_colloid(workspace, project=PROJECT):
    source = load_sources(project)["icons"]

    workspace = Path(workspace)
    destination = workspace / "colloid-source"

    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)

    run_command([
        "git", "clone",
        "--no-checkout",
        source["repository"],
        str(destination),
    ])

    run_command([
        "git", "-C", str(destination),
        "checkout", "--detach",
        source["commit"],
    ])

    result = run_command(
        [
            "git", "-C", str(destination),
            "rev-parse", "HEAD",
        ],
        capture_output=True,
        text=True,
    )

    if result.stdout.strip() != source["commit"]:
        raise ValueError("Colloid commit mismatch")

    return destination


def acquire_bibata(workspace, project=PROJECT):
    source = load_sources(project)["cursor"]

    workspace = Path(workspace)
    destination = workspace / "Bibata-Modern-Ice.tar.xz"

    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)

    run_command([
        "curl",
        "--fail",
        "--location",
        "--silent",
        "--show-error",
        "--proto", "=https",
        "--proto-redir", "=https",
        "--connect-timeout", "20",
        "--max-time", "180",
        "--max-filesize", str(source["size"]),
        "--output", str(destination),
        source["url"],
    ])

    verify_archive(
        destination,
        source["sha256"],
        source["size"],
    )

    return destination
