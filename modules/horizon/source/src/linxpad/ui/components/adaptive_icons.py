"""Horizon Adaptive Icon Engine v0.1."""

import base64
import hashlib
import os
from pathlib import Path
from collections import Counter

from PyQt6.QtCore import QByteArray, QBuffer, QIODevice
from PyQt6.QtGui import QColor, QPixmap

VERSION = "4"

CACHE = Path(
    os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
) / "horizon" / "icons"

BACKGROUND = "#1B2939"


def extract_accent(pixmap):
    image = pixmap.toImage().scaled(48, 48)
    colors = Counter()

    for y in range(image.height()):
        for x in range(image.width()):
            c = image.pixelColor(x, y)

            if c.alpha() < 150:
                continue

            h, s, v, _ = c.getHsv()

            if h < 0 or s < 65 or v < 65:
                continue

            colors[(h // 15) * 15] += 1

    if not colors:
        return "#8BAFC7"

    hue = colors.most_common(1)[0][0]
    return QColor.fromHsv(hue, 120, 235).name()


def generate_icon(item, original):
    if original.isNull():
        return None

    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)

    if not original.save(buffer, "PNG"):
        buffer.close()
        return None

    buffer.close()
    raw = bytes(data)

    app_id = str(
        item.get("desktop_id")
        or item.get("id")
        or item.get("name")
        or "unknown"
    )

    key = hashlib.sha256(
        VERSION.encode() + app_id.encode() + raw
    ).hexdigest()

    CACHE.mkdir(parents=True, exist_ok=True)
    target = CACHE / f"{key}.svg"

    if target.is_file():
        return str(target)

    from .icon_identity import identity_accent

    accent = identity_accent(
        item, extract_accent(original)
    )
    encoded = base64.b64encode(raw).decode("ascii")



    from .semantic_icons import categories_for
    from .icon_matcher import match_icon

    match = match_icon(item, categories_for(app_id))

    if match:
        kind, symbol, glyph = match

        artwork = f"""
        <g transform="translate(28 28) scale(3)"
           color="{accent}"
           fill="{'currentColor' if kind == 'brand' else 'none'}"
           stroke="{'none' if kind == 'brand' else 'currentColor'}"
           stroke-width="1.65"
           stroke-linecap="round"
           stroke-linejoin="round">
            {glyph}
        </g>
        """
    else:
        artwork = f"""
        <image x="28" y="28"
               width="72" height="72"
               preserveAspectRatio="xMidYMid meet"
               xlink:href="data:image/png;base64,{encoded}"/>
        """

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg"
        xmlns:xlink="http://www.w3.org/1999/xlink"
        width="128" height="128"
        viewBox="0 0 128 128">

        <rect x="3" y="3"
              width="122" height="122"
              rx="30" fill="{BACKGROUND}"/>

        <rect x="3.5" y="3.5"
              width="121" height="121"
              rx="30" fill="none"
              stroke="{accent}"
              stroke-opacity="0.22"/>

        {artwork}

    </svg>'''

    temporary = target.with_suffix(".tmp")
    temporary.write_text(svg)
    temporary.replace(target)

    return str(target)
