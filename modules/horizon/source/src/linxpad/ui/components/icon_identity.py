"""Stable application identity differentiation."""

import hashlib

VARIANTS = {
    "file-search": (
        "file-search", "file-text", "book-open",
        "files", "file-scan"
    ),
    "settings": (
        "settings", "sliders-horizontal",
        "sliders-vertical", "cog", "wrench"
    ),
    "folder": (
        "folder", "folder-open",
        "folders", "folder-tree"
    ),
    "image": (
        "image", "images", "image-up",
        "image-plus"
    ),
    "keyboard": (
        "keyboard", "keyboard-music"
    ),
    "file": (
        "file", "files", "file-text"
    ),
    "monitor": (
        "monitor", "monitor-check",
        "monitor-cog"
    ),
    "code-xml": (
        "code-xml", "code", "file-code",
        "square-code"
    ),
}


def identity_number(item):
    identity = str(
        item.get("desktop_id")
        or item.get("id")
        or item.get("name")
        or "unknown"
    )

    return int(
        hashlib.sha256(identity.encode()).hexdigest()[:12],
        16
    )


def differentiate(item, symbol, available):
    variants = [
        v for v in VARIANTS.get(symbol, (symbol,))
        if v in available
    ]

    if not variants:
        return symbol

    return variants[identity_number(item) % len(variants)]


def identity_accent(item, original_accent):
    from PyQt6.QtGui import QColor

    color = QColor(original_accent)
    hue, saturation, value, _ = color.getHsv()

    if hue < 0:
        hue = 205

    offset = (identity_number(item) % 61) - 30

    return QColor.fromHsv(
        (hue + offset) % 360,
        max(90, min(saturation, 155)),
        max(215, value)
    ).name()
