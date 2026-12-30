from .transaction import Transaction
from .backup import checksum


def uninstall(state=None, roots=None, force=False):
    with Transaction(state, roots, force=force) as tx:
        store = tx.originals
        records = list(store.records["files"].values())

        # Validate all backups before modifying targets.
        for record in records:
            if record["existed"]:
                digest = record["sha256"]
                data = (store.objects / digest).read_bytes()

                if checksum(data) != digest:
                    raise ValueError("Corrupted original backup")

        # Capture current installation for failure recovery.
        for record in records:
            tx.snapshot.capture(
                record["root"],
                record["relative"],
            )

        restored = store.restore_all()

        # Retire active manifest after successful restoration.
        store.manifest.unlink(missing_ok=True)

        return restored
