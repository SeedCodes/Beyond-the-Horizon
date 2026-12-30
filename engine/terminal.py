import getpass
import re
from pathlib import Path

from .paths import PROJECT
from .planner import FileOperation


def add_terminal_shell(plan, identity=None, project=PROJECT):
    source = Path(project) / "modules" / "terminal"

    if identity is None:
        identity = getpass.getuser().upper()

    if not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", identity):
        raise ValueError("Invalid terminal identity")

    zshrc = (source / "zshrc").read_bytes()
    starship = (source / "starship.toml").read_text()

    if starship.count("@IDENTITY@") != 1:
        raise ValueError("Unexpected Starship template")

    starship = starship.replace("@IDENTITY@", identity)

    plan.add(FileOperation(
        module="terminal",
        root="home",
        relative=".zshrc",
        data=zshrc,
        mode=0o644,
    ))

    plan.add(FileOperation(
        module="terminal",
        root="config",
        relative="starship.toml",
        data=starship.encode(),
        mode=0o644,
    ))
