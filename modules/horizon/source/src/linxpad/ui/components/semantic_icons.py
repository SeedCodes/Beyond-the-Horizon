"""Offline semantic SVG symbol selection for Horizon."""

from functools import lru_cache
from pathlib import Path

from ...services.desktop import application_dirs

SYMBOLS = {
    "browser": '<circle cx="12" cy="12" r="9"/>'
               '<ellipse cx="12" cy="12" rx="4" ry="9"/>'
               '<path d="M3 12h18"/>',

    "code": '<path d="m8 6-6 6 6 6m8-12 6 6-6 6M14 3l-4 18"/>',

    "terminal": '<rect x="2" y="4" width="20" height="16" rx="3"/>'
                '<path d="m6 9 4 3-4 3m7 0h5"/>',

    "music": '<path d="M9 18V5l11-2v13"/>'
             '<ellipse cx="6" cy="18" rx="3" ry="2"/>'
             '<ellipse cx="17" cy="16" rx="3" ry="2"/>',

    "video": '<rect x="3" y="4" width="18" height="16" rx="3"/>'
             '<path d="m10 8 6 4-6 4z"/>',

    "game": '<rect x="2" y="6" width="20" height="12" rx="5"/>'
            '<path d="M5 12h6M8 9v6M16 10h.1M19 14h.1"/>',

    "graphics": '<circle cx="8" cy="8" r="4"/>'
                '<rect x="12" y="12" width="9" height="9" rx="1"/>'
                '<path d="m3 21 5-9 5 9z"/>',

    "image": '<rect x="3" y="3" width="18" height="18" rx="3"/>'
             '<circle cx="8" cy="8" r="2"/>'
             '<path d="m3 18 6-6 4 4 4-5 4 5"/>',

    "mail": '<rect x="2" y="5" width="20" height="14" rx="3"/>'
            '<path d="m3 7 9 7 9-7"/>',

    "settings": '<circle cx="12" cy="12" r="4"/>'
                '<path d="M12 2v4m0 12v4M2 12h4m12 0h4'
                'M5 5l3 3m8 8 3 3M5 19l3-3m8-8 3-3"/>',

    "calculator": '<rect x="5" y="2" width="14" height="20" rx="2"/>'
                  '<path d="M8 6h8M8 11h2m4 0h2'
                  'M8 15h2m4 0h2M8 19h2m4 0h2"/>',

    "security": '<path d="m12 2 9 4v6c0 5-5 8-9 10'
                '-4-2-9-5-9-10V6z"/>'
                '<path d="m8 12 3 3 5-6"/>',

    "education": '<path d="M12 5C8 2 4 3 2 4v15'
                 'c4-2 7-1 10 1 3-2 6-3 10-1V4'
                 'c-2-1-6-2-10 1zM12 5v15"/>',

    "files": '<path d="M3 7V5h7l3 3h8v12H3z"/>',

    "document": '<path d="M6 3h8l4 4v14H6z"/>'
                '<path d="M14 3v5h4M9 12h6M9 16h6"/>',

    "info": '<circle cx="12" cy="12" r="9"/>'
            '<path d="M12 11v6M12 7h.01"/>',

    "network": '<circle cx="12" cy="5" r="3"/>'
               '<circle cx="5" cy="19" r="3"/>'
               '<circle cx="19" cy="19" r="3"/>'
               '<path d="m11 8-5 8m7-8 5 8M8 19h8"/>',

    "utility": '<rect x="3" y="3" width="7" height="7" rx="2"/>'
               '<rect x="14" y="3" width="7" height="7" rx="2"/>'
               '<rect x="3" y="14" width="7" height="7" rx="2"/>'
               '<rect x="14" y="14" width="7" height="7" rx="2"/>',
}

RULES = [
    ("WebBrowser", "browser"),
    ("TerminalEmulator", "terminal"),
    ("IDE", "code"),
    ("TextEditor", "document"),
    ("Email", "mail"),
    ("FileManager", "files"),
    ("Calculator", "calculator"),
    ("Security", "security"),
    ("Documentation", "info"),
    ("VectorGraphics", "graphics"),
    ("Photography", "image"),
    ("Video", "video"),
    ("Audio", "music"),
    ("Music", "music"),
    ("Game", "game"),
    ("Development", "code"),
    ("Education", "education"),
    ("Graphics", "graphics"),
    ("Office", "document"),
    ("Settings", "settings"),
    ("Network", "network"),
    ("System", "utility"),
    ("Utility", "utility"),
]


@lru_cache(maxsize=512)
def categories_for(app_id):
    filename = app_id.removesuffix(".desktop") + ".desktop"

    for directory in application_dirs():
        root = Path(directory)

        if not root.is_dir():
            continue

        direct = root / filename
        candidates = [direct] if direct.is_file() else []

        if not candidates:
            candidates = [
                p for p in root.rglob("*.desktop")
                if str(p.relative_to(root)).replace("/", "-") == filename
            ]

        for path in candidates:
            try:
                active = False

                for line in path.read_text(
                    encoding="utf-8", errors="ignore"
                ).splitlines():

                    line = line.strip()

                    if line == "[Desktop Entry]":
                        active = True
                        continue

                    if active and line.startswith("["):
                        break

                    if active and line.startswith("Categories="):
                        return frozenset(
                            line.split("=", 1)[1].split(";")
                        )

                return frozenset()

            except OSError:
                continue

    return frozenset()


def select_symbol(item):
    app_id = str(
        item.get("desktop_id") or item.get("id") or ""
    )

    categories = categories_for(app_id)

    for category, symbol in RULES:
        if category in categories:
            return SYMBOLS[symbol]

    return None
