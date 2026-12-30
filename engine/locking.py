import fcntl
import os
from contextlib import contextmanager
from pathlib import Path

from .paths import INSTALL_STATE


class OperationBusy(RuntimeError):
    pass


@contextmanager
def operation_lock(state=INSTALL_STATE):
    state = Path(state)
    state.mkdir(parents=True, exist_ok=True, mode=0o700)

    lock = state / "operation.lock"

    fd = os.open(
        lock,
        os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW,
        0o600,
    )

    try:
        try:
            fcntl.flock(
                fd,
                fcntl.LOCK_EX | fcntl.LOCK_NB
            )
        except BlockingIOError:
            raise OperationBusy(
                "Another Beyond the Horizon operation is running."
            ) from None

        yield

    finally:
        os.close(fd)
