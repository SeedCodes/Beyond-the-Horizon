import json
import os
from pathlib import Path

from .paths import INSTALL_STATE, TARGET_ROOTS
from .backup import BackupStore, atomic_write
from .locking import operation_lock
from .conflicts import require_clean
from .asset_manifest import AssetManifest
from .asset_ownership import ASSET_GROUPS, plan_asset_group
from .asset_transaction import install_asset_group
from .asset_removal import uninstall_asset_group
from .asset_recovery import recover_assets
from .recovery import recover
from .restore import uninstall


class Coordinator:

    def __init__(self, state=None, roots=None):
        self.state = Path(state or INSTALL_STATE)
        self.roots = {
            key: Path(value)
            for key, value in
            (roots or TARGET_ROOTS).items()
        }

        self.icons = self.roots["data"] / "icons"
        self.journal = self.state / "operation.json"
        self.coordinator_lock = (
            self.state / "coordinator-lock"
        )

        for path in (
            self.state, *self.roots.values()
        ):
            if not path.is_absolute():
                raise ValueError("Absolute paths required")

            for parent in (path, *path.parents):
                if parent.is_symlink():
                    raise ValueError(
                        f"Unsafe path: {parent}"
                    )

    def root_record(self):
        return {
            key: str(value)
            for key, value in self.roots.items()
        }

    def save(self, record):
        atomic_write(
            self.journal,
            (
                json.dumps(record, indent=2) + "\n"
            ).encode(),
        )

    def load(self):
        if self.journal.is_symlink():
            raise ValueError("Unsafe operation journal")

        if not self.journal.exists():
            return None

        record = json.loads(
            self.journal.read_text()
        )

        if record.get("version") != 1:
            raise ValueError("Invalid journal version")

        if record.get("roots") != self.root_record():
            raise ValueError("Destination roots changed")

        if record.get("operation") not in (
            "install", "uninstall"
        ):
            raise ValueError("Invalid operation")

        if record.get("phase") not in (
            "assets", "files", "complete"
        ):
            raise ValueError("Invalid operation phase")

        groups = record.get("groups")

        if (
            not isinstance(groups, list)
            or any(
                group not in ASSET_GROUPS
                for group in groups
            )
            or len(set(groups)) != len(groups)
        ):
            raise ValueError("Invalid asset groups")

        AssetManifest(
            self.state, self.icons
        ).validate(record["previous_assets"])

        return record

    def ensure_idle(self):
        if self.load() is not None:
            raise RuntimeError(
                "Unfinished coordinated operation. "
                "Recovery required."
            )

        for name in ("pending", "asset-pending.json"):
            if os.path.lexists(self.state / name):
                raise RuntimeError(
                    f"Unfinished transaction: {name}"
                )

        if os.path.lexists(
            self.icons / ".bth-asset-pending"
        ):
            raise RuntimeError(
                "Unidentified asset workspace. "
                "Manual inspection required."
            )

    def preflight(self, plan=None):
        store = BackupStore(
            self.state, self.roots
        )

        require_clean(store)

        manifest = AssetManifest(
            self.state, self.icons
        )

        owned = manifest.load()
        decisions = {}

        for group in ASSET_GROUPS:
            if plan is None and not any(
                name in owned
                for name in ASSET_GROUPS[group]
            ):
                decisions[group] = "unmanaged"
                continue

            decisions[group] = plan_asset_group(
                self.icons, group, owned
            )["action"]

        if plan is not None:
            targets = set()

            for operation in plan.operations:
                target = store.target(
                    operation.root,
                    operation.relative,
                )

                if any(
                    target == existing
                    or target in existing.parents
                    or existing in target.parents
                    for existing in targets
                ):
                    raise ValueError(
                        f"Overlapping target: {target}"
                    )

                targets.add(target)

        return owned, decisions

    def install(self, plan, staged):
        with operation_lock(self.coordinator_lock):
            self.ensure_idle()

            previous, decisions = self.preflight(plan)

            groups = [
                group for group, action
                in decisions.items()
                if action == "install"
            ]

            # Validate all required staged groups before
            # changing any installation destination.
            for group in groups:
                names = ASSET_GROUPS[group]

                for name in names:
                    if name not in staged:
                        raise ValueError(
                            f"Missing staged asset: {name}"
                        )

                parents = {
                    Path(staged[name]).parent
                    for name in names
                }

                if len(parents) != 1:
                    raise ValueError(
                        "Asset group must share staging root"
                    )

                checked = plan_asset_group(
                    parents.pop(), group
                )

                if checked["action"] != "reuse-unmanaged":
                    raise ValueError(
                        "Invalid staged asset group"
                    )

            record = {
                "version": 1,
                "operation": "install",
                "phase": "assets",
                "roots": self.root_record(),
                "groups": groups,
                "previous_assets": previous,
            }

            self.save(record)

            try:
                for group in groups:
                    install_asset_group(
                        group, staged,
                        self.state, self.icons,
                    )

                record["phase"] = "files"
                record["commit_tracking"] = True
                self.save(record)

                count = plan.execute(
                    self.state, self.roots
                )

                record["phase"] = "complete"
                self.save(record)

                self.journal.unlink()

                return count

            except BaseException:
                # Preserve the journal for explicit recovery.
                raise

    def uninstall(self):
        with operation_lock(self.coordinator_lock):
            self.ensure_idle()

            previous, decisions = self.preflight()

            groups = [
                group for group, action
                in decisions.items()
                if action == "reuse-managed"
            ]

            record = {
                "version": 1,
                "operation": "uninstall",
                "phase": "files",
                "roots": self.root_record(),
                "groups": groups,
                "previous_assets": previous,
            }

            self.save(record)

            count = uninstall(
                self.state, self.roots
            )

            record["phase"] = "assets"
            self.save(record)

            for group in groups:
                uninstall_asset_group(
                    group, self.state, self.icons
                )

            record["phase"] = "complete"
            self.save(record)
            self.journal.unlink()

            return count

    def recover(self):
        with operation_lock(self.coordinator_lock):
            record = self.load()

            if record is None:
                if os.path.lexists(
                    self.state / "asset-pending.json"
                ):
                    return recover_assets(
                        self.state, self.icons
                    )

                if os.path.lexists(
                    self.state / "pending"
                ):
                    return recover(
                        self.state, self.roots
                    )

                if os.path.lexists(
                    self.icons / ".bth-asset-pending"
                ):
                    raise RuntimeError(
                        "Unidentified asset workspace"
                    )

                return "nothing-to-recover"

            if record["phase"] == "complete":
                if os.path.lexists(self.state / "pending"):
                    recover(self.state, self.roots)

                self.journal.unlink()
                return "completed-operation-retired"

            if os.path.lexists(
                self.state / "asset-pending.json"
            ):
                recover_assets(
                    self.state, self.icons
                )

            if os.path.lexists(
                self.state / "pending"
            ):
                recover(self.state, self.roots)

            if os.path.lexists(
                self.icons / ".bth-asset-pending"
            ):
                raise RuntimeError(
                    "Unidentified asset workspace"
                )

            if record["operation"] == "uninstall":
                # Resume restoration, then remove only
                # groups owned by this installation.
                uninstall(self.state, self.roots)

                for group in record["groups"]:
                    uninstall_asset_group(
                        group, self.state, self.icons
                    )

                self.journal.unlink()
                return "uninstallation-recovered"

            if record["phase"] == "files":
                if record.get("commit_tracking") is not True:
                    raise RuntimeError(
                        "Ambiguous file commit boundary. "
                        "Installation preserved for inspection."
                    )

                # Tracked successful commits advance the
                # journal to complete before snapshot retirement.
                # Otherwise file recovery has rolled back
                # the interrupted transaction.
                record["phase"] = "assets"
                self.save(record)

            # Installation stopped before the file phase.
            # Remove only newly owned asset groups.
            manifest = AssetManifest(
                self.state, self.icons
            )

            for group in reversed(record["groups"]):
                current = manifest.load()

                names = ASSET_GROUPS[group]

                if any(
                    name in current
                    for name in names
                ):
                    if any(
                        name in record["previous_assets"]
                        for name in names
                    ):
                        raise RuntimeError(
                            "Original ownership conflict"
                        )

                    uninstall_asset_group(
                        group, self.state, self.icons
                    )

            self.journal.unlink()
            return "installation-assets-rolled-back"
