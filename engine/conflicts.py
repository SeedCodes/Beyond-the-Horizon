import stat

from .backup import checksum


class ConfigurationConflict(RuntimeError):
    pass


def fingerprint(path):
    if not path.exists():
        return {"existed": False}

    return {
        "existed": True,
        "sha256": checksum(path.read_bytes()),
        "mode": stat.S_IMODE(path.stat().st_mode),
    }


def detect_conflicts(store):
    conflicts = []

    for record in store.records["files"].values():
        target = store.target(
            record["root"], record["relative"]
        )

        expected = record.get("installed")

        if expected is None:
            conflicts.append(target)
            continue

        if fingerprint(target) != expected:
            conflicts.append(target)

    return conflicts


def require_clean(store):
    conflicts = detect_conflicts(store)

    if conflicts:
        details = "\n".join(str(path) for path in conflicts)

        raise ConfigurationConflict(
            "Modified managed files detected:\n" + details
        )
