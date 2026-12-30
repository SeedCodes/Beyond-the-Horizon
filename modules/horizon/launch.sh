#!/bin/sh

set -eu

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

export QT_QPA_PLATFORM=wayland
export QT_WAYLAND_SHELL_INTEGRATION=layer-shell
export PYTHONPATH="$ROOT/source/src"

exec /usr/bin/python3 "$ROOT/entrypoint.py" "$@"
