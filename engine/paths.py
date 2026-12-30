import os
from pathlib import Path


def xdg_path(variable, fallback):
    value = os.environ.get(variable)

    if value and Path(value).is_absolute():
        return Path(value)

    return fallback


HOME = Path.home()

CONFIG = xdg_path("XDG_CONFIG_HOME", HOME / ".config")
DATA = xdg_path("XDG_DATA_HOME", HOME / ".local/share")
STATE = xdg_path("XDG_STATE_HOME", HOME / ".local/state")

PROJECT = Path(__file__).resolve().parents[1]

INSTALL_STATE = STATE / "beyond-the-horizon" / "installer"

TARGET_ROOTS = {
    "home": HOME,
    "config": CONFIG,
    "data": DATA,
}
