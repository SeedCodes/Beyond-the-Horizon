from pathlib import Path

from .paths import PROJECT, TARGET_ROOTS
from .planner import build_base_plan
from .terminal import add_terminal_shell
from .appearance import add_appearance
from .horizon import add_horizon
from .applications import add_favorites, add_visibility


def build_install_plan(
    project=PROJECT,
    roots=None,
    identity=None,
    system_share=Path("/usr/share"),
):
    roots = dict(roots or TARGET_ROOTS)

    plan = build_base_plan(project)

    add_terminal_shell(
        plan, identity=identity, project=project
    )

    add_appearance(
        plan, project=project,
        data_root=Path(roots["data"]),
    )

    add_horizon(
        plan, project, roots, system_share
    )

    add_favorites(
        plan, project, roots, system_share
    )

    add_visibility(
        plan, project, roots, system_share
    )

    return plan
