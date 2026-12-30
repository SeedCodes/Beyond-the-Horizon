from dataclasses import dataclass
from pathlib import Path

from .paths import PROJECT
from .transaction import Transaction


@dataclass(frozen=True)
class FileOperation:
    module: str
    root: str
    relative: str
    data: bytes
    mode: int = 0o644


class InstallPlan:

    def __init__(self):
        self.operations = []
        self.destinations = set()

    def add(self, operation):
        relative = Path(operation.relative)

        if (
            relative.is_absolute()
            or ".." in relative.parts
            or not relative.parts
        ):
            raise ValueError("Unsafe destination")

        key = (operation.root, str(relative))

        if key in self.destinations:
            raise ValueError(f"Duplicate destination: {key}")

        self.destinations.add(key)
        self.operations.append(operation)

    def summary(self):
        counts = {}

        for operation in self.operations:
            counts[operation.module] = (
                counts.get(operation.module, 0) + 1
            )

        return counts

    def execute(self, state=None, roots=None, force=False):
        with Transaction(state, roots, force=force) as tx:
            targets = set()

            # Validate destinations before writing anything.
            for operation in self.operations:
                target = tx.originals.target(
                    operation.root, operation.relative
                )

                if any(
                    target == existing
                    or target in existing.parents
                    or existing in target.parents
                    for existing in targets
                ):
                    raise ValueError(
                        f"Overlapping destination: {target}"
                    )

                targets.add(target)

            for operation in self.operations:
                tx.apply(
                    operation.root,
                    operation.relative,
                    operation.data,
                    operation.mode,
                )

        return len(self.operations)


def add_cosmic_config(plan, module, project=PROJECT):
    source = Path(project) / "modules" / module / "config"

    if not source.is_dir():
        raise FileNotFoundError(source)

    for path in sorted(source.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"Unsafe source: {path}")

        if not path.is_file():
            continue

        relative = path.relative_to(source)

        # Favorites require separate application validation.
        if relative.parts[0] == "com.system76.CosmicAppList":
            continue

        if not relative.parts[0].startswith("com.system76."):
            raise ValueError(f"Unexpected config: {relative}")

        plan.add(FileOperation(
            module=module,
            root="config",
            relative=str(Path("cosmic") / relative),
            data=path.read_bytes(),
        ))


def build_base_plan(project=PROJECT):
    plan = InstallPlan()

    for module in ("panel", "dock", "workspaces", "terminal"):
        add_cosmic_config(plan, module, project)

    return plan
