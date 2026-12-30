"""Horizon identity-aware offline icon matcher."""

import json
import re
from pathlib import Path
from functools import lru_cache

LIBRARY = (
    Path(__file__).resolve().parents[2]
    / "icons" / "library"
)

# Reusable concepts, not individual application artwork.
CONCEPTS = {
    "bluetooth": "bluetooth",
    "printer": "printer",
    "printing": "printer",
    "display": "monitor",
    "monitor": "activity",
    "screenshot": "camera",
    "scanner": "scan",
    "scanning": "scan",
    "disk": "hard-drive",
    "archive": "file-archive",
    "compression": "file-archive",
    "keyboard": "keyboard",
    "password": "key-round",
    "security": "shield",
    "network": "network",
    "wifi": "wifi",
    "spreadsheet": "file-spreadsheet",
    "presentation": "presentation",
    "calculator": "calculator",
    "terminal": "terminal",
    "editor": "file-pen",
    "viewer": "file-search",
    "image": "image",
    "graphics": "shapes",
    "music": "music",
    "video": "video",
    "audio": "headphones",
    "email": "mail",
    "browser": "globe",
    "game": "gamepad-2",
    "usb": "usb",
    "language": "languages",
    "settings": "settings",
    "configuration": "sliders-horizontal",
    "filemanager": "folder",
    "files": "folder",
    "development": "code-xml",
    "documentation": "book-open",
    "search": "search",
}

STOP_WORDS = {
    "application", "app", "manager", "tool",
    "system", "cosmic", "gnome", "kde",
    "desktop", "the", "for", "and", "of",
}

@lru_cache(maxsize=2)
def library(name):
    return json.loads(
        (LIBRARY / f"{name}.json").read_text()
    )


def normalize(value):
    return re.sub(r"[^a-z0-9]", "", value.lower())


def words(value):
    return re.findall(r"[a-z0-9]+", value.lower())


def render_body(collection, name):
    data = library(collection)
    entry = data["icons"].get(name)

    if not entry:
        return None

    width = entry.get("width", data.get("width", 24))
    height = entry.get("height", data.get("height", 24))

    scale = 24 / max(width, height)
    x = (24 - width * scale) / 2
    y = (24 - height * scale) / 2

    body = entry["body"]

    return (
        f'<g transform="translate({x} {y}) '
        f'scale({scale})" color="currentColor">'
        f'{body}</g>'
    )


@lru_cache(maxsize=1)
def brand_index():
    return {
        normalize(name): name
        for name in library("simple-icons")["icons"]
    }


def match_brand(item):
    name = item.get("name") or ""
    app_id = item.get("desktop_id") or item.get("id") or ""

    candidates = [
        normalize(name),
        normalize(app_id.split(".")[-1]),
    ]

    for candidate in candidates:
        if len(candidate) < 4:
            continue

        match = brand_index().get(candidate)

        if match:
            return match

    return None


def match_symbol(item, categories):
    icons = library("lucide")["icons"]

    name = item.get("name") or ""
    app_id = item.get("desktop_id") or item.get("id") or ""
    comment = item.get("comment") or ""

    scores = {}

    def add(symbol, score):
        if symbol in icons:
            scores[symbol] = max(
                scores.get(symbol, 0), score
            )

    sources = [
        (words(name), 100),
        (words(app_id), 80),
        (words(comment), 35),
        ([c.lower() for c in categories], 50),
    ]

    for tokens, weight in sources:
        for position, token in enumerate(tokens):
            if token in STOP_WORDS:
                continue

            token = token.removesuffix("s") \
                if token not in CONCEPTS else token

            if token in CONCEPTS:
                add(CONCEPTS[token], weight - position)

            if token in icons:
                add(token, weight - position - 5)

    if not scores:
        return None

    return max(scores, key=scores.get)


def match_icon(item, categories):
    brand = match_brand(item)

    if brand:
        body = render_body("simple-icons", brand)

        if body:
            return "brand", brand, body

    symbol = match_symbol(item, categories)

    if symbol:
        from .icon_identity import differentiate

        symbol = differentiate(
            item, symbol, library("lucide")["icons"]
        )

        body = render_body("lucide", symbol)

        if body:
            return "symbol", symbol, body

    return None
