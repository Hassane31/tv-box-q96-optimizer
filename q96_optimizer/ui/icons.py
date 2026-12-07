"""Crisp embedded SVG icons rendered cleanly on HiDPI displays."""

from __future__ import annotations

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

_SVGS: dict[str, str] = {
    "dashboard": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="3" width="7" height="9" rx="2"/>'
        '<rect x="14" y="3" width="7" height="5" rx="2"/>'
        '<rect x="14" y="12" width="7" height="9" rx="2"/>'
        '<rect x="3" y="16" width="7" height="5" rx="2"/>'
        "</svg>"
    ),
    "ram": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="4" y="6" width="16" height="12" rx="2"/>'
        '<path d="M8 6V3M12 6V3M16 6V3M8 21v-3M12 21v-3M16 21v-3"/>'
        '<rect x="8" y="10" width="8" height="4" rx="1"/>'
        "</svg>"
    ),
    "apps": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="3" width="8" height="8" rx="2"/>'
        '<rect x="13" y="3" width="8" height="8" rx="2"/>'
        '<rect x="3" y="13" width="8" height="8" rx="2"/>'
        '<path d="M17 13v8M13 17h8"/>'
        "</svg>"
    ),
    "optimize": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M13 2L4 14h7l-1 8 9-12h-7l1-8z"/>'
        "</svg>"
    ),
    "device": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="2" y="5" width="20" height="12" rx="2"/>'
        '<path d="M8 21h8M12 17v4"/>'
        "</svg>"
    ),
    "refresh": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M21 12a9 9 0 1 1-2.64-6.36"/>'
        '<polyline points="21 3 21 9 15 9"/>'
        "</svg>"
    ),
    "power": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M18.36 6.64a9 9 0 1 1-12.73 0"/>'
        '<line x1="12" y1="2" x2="12" y2="12"/>'
        "</svg>"
    ),
    "shield": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>'
        '<path d="m9 12 2 2 4-4"/>'
        "</svg>"
    ),
    "wifi": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M5 12.55a11 11 0 0 1 14.08 0"/>'
        '<path d="M8.53 16.11a6 6 0 0 1 6.95 0"/>'
        '<circle cx="12" cy="20" r="1"/>'
        "</svg>"
    ),
}


def make_icon(name: str, color: str = "#E2E8F0", size: int = 20) -> QIcon:
    """Render an embedded SVG icon into a QIcon."""
    template = _SVGS.get(name, _SVGS["device"])
    svg_bytes = QByteArray(template.format(color=color).encode("utf-8"))
    renderer = QSvgRenderer(svg_bytes)
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return QIcon(pixmap)
