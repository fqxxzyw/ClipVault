from functools import lru_cache

from PySide6.QtCore import QByteArray, QRect, QRectF, Qt
from PySide6.QtGui import QIcon, QIconEngine, QImage, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

PATHS = {
    "email": '<rect x="2" y="4.5" width="20" height="15" rx="3"/><path d="m3 6.5 8 6a1.7 1.7 0 0 0 2 0l8-6"/>',
    "lock": '<rect x="4.5" y="10" width="15" height="11" rx="2.5"/><path d="M8 10V7a4 4 0 0 1 8 0v3m-4 5v2"/>',
    "edit": '<path d="m4 15 12-12a2 2 0 0 1 3 0l2 2a2 2 0 0 1 0 3L9 20l-6 1Z M14 5l5 5"/>',
    "minimize": '<path d="M4 12h16"/>',
    "maximize": '<rect x="4" y="4" width="16" height="16" rx="1"/>',
    "restore": '<rect x="3" y="7" width="14" height="14" rx="1"/><path d="M7 7V3h14v14h-4"/>',
    "file": '<path d="M6 2h8l4 4v16H6ZM14 2v5h4M9 12h6M9 16h6"/>',
    "image": '<rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="8" cy="8" r="2"/><path d="m3 18 6-6 4 4 4-6 4 7"/>',
    "stats": '<path d="M4 20h17M7 20V10h3v10M13 20V4h3v16M19 20v-7"/>',
    "emoji": '<circle cx="12" cy="12" r="9"/><path d="M7 14c3 4 7 4 10 0M8 8v2m8-2v2"/>',
    "mini": '<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M3 9h18M13 13h5v4h-5Z"/>',
    "clipboard": '<rect x="5" y="5" width="14" height="16" rx="3"/><rect x="8" y="3" width="8" height="4" rx="2"/><path d="M9 11h6m-6 4h4"/>',
    "star": '<path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-3-5.6 3 1.1-6.2L3 9.6l6.2-.9Z"/>',
    "pin": '<path d="m9 3 6 0-1 6 4 4v2H6v-2l4-4ZM12 15v7"/>',
    "settings": '<path d="m9.5 3 .6-1h3.8l.8 2.5 2 .9 2.5-1 2 3.4-1.9 1.9v4.5l1.9 2-2 3.4-2.5-1-2 .9-.8 2.5h-3.8l-.8-2.5-2-.9-2.5 1-2-3.4 1.9-2V9.7L2.8 7.8l2-3.4 2.5 1 2-.9Z"/><circle cx="12" cy="12" r="3.5"/>',
    "history": '<path d="M3 11a9 9 0 1 1 2.3 7M3 5v6h6M12 7v5l3 2"/>',
    "drafts": '<rect x="2.5" y="4" width="19" height="16" rx="3"/><path d="M3 9h18m-14-2.5h.1m3 0h.1M7 13h9M7 16h5"/>',
    "sort-up": '<path d="M5 20V4L2 7m3-3 3 3M12 19h9m-9-5h7m-7-5h5"/>',
    "lines": '<path d="M4 5h16M4 10h14M4 15h16M4 20h9"/>',
    "palette": '<path d="M12 21a9 9 0 1 1 9-9c0 4-3 4-5 4s-2 1-2 2c1 2 0 3-2 3Z"/><path stroke-width="3" d="M7 12h.1M10 8h.1M15 8h.1M17 12h.1"/>',
    "keyboard": '<rect x="2" y="5" width="20" height="14" rx="3"/><path d="M6 9h.3m3.6 0h.3m3.6 0h.3m3.6 0h.3M6 12h.3m3.6 0h.3m3.6 0h.3m3.6 0h.3M8 15h8"/>',
    "markdown": '<rect x="2" y="5" width="20" height="14" rx="3"/><path d="M6 15V9l3 3 3-3v6m5-6v6m-2-2 2 2 2-2"/>',
    "filter-off": '<path d="M4 4h16M7 10h10M10 16h4M16 15l5 5m0-5-5 5"/>',
    "search": '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/>',
    "pause": '<path d="M8 5v14M16 5v14"/>',
    "play": '<path d="m8 4 12 8-12 8Z"/>',
    "copy": '<rect x="8" y="8" width="12" height="13" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/>',
    "trash": '<path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7"/>',
    "external": '<path d="M14 3h7v7m0-7L10 14M10 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-5"/>',
    "code": '<path d="m8 6-6 6 6 6m8-12 6 6-6 6m-3-15-2 18"/>',
    "shield": '<path d="M12 2 3 6v6c0 5 9 10 9 10s9-5 9-10V6ZM8 12l3 3 5-6"/>',
    "text": '<path d="M4 5h16M12 5v15m-5 0h10"/>',
    "link": '<path d="m10 8 3-3a5 5 0 0 1 7 7l-3 3m-3 1-3 3a5 5 0 0 1-7-7l3-3m1 6 8-8"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10v1"/>',
    "check": '<path d="m4 12 5 5L20 6"/>',
    "folder": '<path d="M3 6h6l2 3h10v11H3Z"/>',
    "close": '<path d="m6 6 12 12M6 18 18 6"/>',
    "sort": '<path d="M5 4v16m-3-3 3 3 3-3M12 5h9m-9 5h7m-7 5h5"/>',
    "refresh": '<path d="M20 7a9 9 0 1 0 1 7M20 2v6h-6"/>',
    "list": '<path d="M9 6h12M9 12h12M9 18h12M3 6h2M3 12h2M3 18h2"/>',
    "grid": '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
    "select": '<rect x="3" y="3" width="18" height="18" rx="4"/><path d="m7 12 3 3 7-7"/>',
    "add": '<path d="M12 4v16M4 12h16"/>',
}


class SvgEngine(QIconEngine):
    """Rasterize from the SVG at the target screen density, including fractional DPI."""

    def __init__(self, data):
        super().__init__()
        self.data = data
        self.renderer = QSvgRenderer(data)

    def clone(self):
        return SvgEngine(self.data)

    def paint(self, painter, rect, mode, state):
        painter.save()
        if mode == QIcon.Mode.Disabled:
            painter.setOpacity(painter.opacity() * 0.42)
        self.renderer.render(painter, QRectF(rect))
        painter.restore()

    def pixmap(self, size, mode, state):
        pixmap = QPixmap(size)
        pixmap.fill(Qt.GlobalColor.transparent)
        with QPainter(pixmap) as painter:
            self.paint(painter, QRect(0, 0, size.width(), size.height()), mode, state)
        return pixmap

    def scaledPixmap(self, size, mode, state, scale):
        result = self.pixmap(size * scale, mode, state)
        result.setDevicePixelRatio(scale)
        return result


@lru_cache(maxsize=192)
def icon(name: str, color: str = "#73849a", size: int = 24) -> QIcon:
    drawing = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24">'
        f'<g fill="none" stroke="{color}" stroke-width="1.75" '
        f'stroke-linecap="round" stroke-linejoin="round">{PATHS[name]}</g></svg>'
    )
    return QIcon(SvgEngine(QByteArray(drawing.encode())))


@lru_cache(maxsize=128)
def thumbnail_icon(data: bytes) -> QIcon:
    return QIcon(QPixmap.fromImage(QImage.fromData(data, "PNG")))
