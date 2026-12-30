import ctypes
import errno
import os


AT_FDCWD = -100
RENAME_NOREPLACE = 1


def rename_noreplace(source, destination):
    libc = ctypes.CDLL(None, use_errno=True)

    try:
        renameat2 = libc.renameat2
    except AttributeError:
        raise OSError(
            errno.ENOSYS,
            "Atomic no-overwrite rename unavailable",
        ) from None

    renameat2.argtypes = [
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_uint,
    ]

    renameat2.restype = ctypes.c_int

    result = renameat2(
        AT_FDCWD,
        os.fsencode(source),
        AT_FDCWD,
        os.fsencode(destination),
        RENAME_NOREPLACE,
    )

    if result != 0:
        error = ctypes.get_errno()

        raise OSError(
            error,
            os.strerror(error),
            str(destination),
        )


def directory_identity(path):
    import stat

    info = os.lstat(path)

    if not stat.S_ISDIR(info.st_mode):
        raise ValueError(f"Unsafe directory: {path}")

    return [info.st_dev, info.st_ino]


def require_directory_identity(path, expected):
    if directory_identity(path) != expected:
        raise RuntimeError(
            f"Directory identity changed: {path}"
        )
