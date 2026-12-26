from datetime import datetime

from PySide6.QtCore import QAbstractListModel, QModelIndex, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QStyle, QStyledItemDelegate

from clipvault.database.models import TYPE_LABELS, ClipSummary
from clipvault.ui.i18n import tr
from clipvault.ui.icons import icon, thumbnail_icon
from clipvault.ui.styles import PALETTES, TYPE_COLORS


def relative_time(timestamp: str) -> str:
    try:
        date = datetime.fromisoformat(timestamp)
        age = max((datetime.now(date.tzinfo) - date).total_seconds(), 0)
        if age < 60:
            return tr("Just now")
        if age < 3600:
            return tr("{count}m ago", count=int(age // 60))
        if age < 86400:
            return tr("{count}h ago", count=int(age // 3600))
        return date.astimezone().strftime("%m/%d %H:%M")
    except ValueError:
        return ""


class ClipListModel(QAbstractListModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.items: list[ClipSummary] = []

    def rowCount(self, parent=None):
        parent = QModelIndex() if parent is None else parent
        return 0 if parent.isValid() else len(self.items)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self.items):
            return None
        item = self.items[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            return item.title or item.preview
        if role == Qt.ItemDataRole.UserRole:
            return item
        if role == Qt.ItemDataRole.AccessibleTextRole:
            return " · ".join(
                filter(None, [tr(TYPE_LABELS[item.content_type]), item.title, item.preview])
            )
        return None

    def replace(self, items):
        self.beginResetModel()
        self.items = list(items)
        self.endResetModel()

    def append(self, items):
        if not items:
            return
        start = len(self.items)
        self.beginInsertRows(QModelIndex(), start, start + len(items) - 1)
        self.items.extend(items)
        self.endInsertRows()


class ClipCardDelegate(QStyledItemDelegate):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.theme = "dark"
        self.font_size = 13
        self.grid_mode = False
        self.batch_mode = False

    def sizeHint(self, option, index):
        if self.grid_mode:
            return QSize(max(125, self.parent().gridSize().width() - 2), 154)
        return QSize(245, 78 + max(0, self.font_size - 13) * 3)

    def paint(self, painter: QPainter, option, index):
        item = index.data(Qt.ItemDataRole.UserRole)
        if not item:
            return
        colors = PALETTES[self.theme]
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        rect = QRectF(option.rect).adjusted(1, 1, -5, -6)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setClipRect(rect.adjusted(-1, -1, 1, 1))
        painter.setBrush(QColor(colors["selected" if selected else "hover" if hovered else "card"]))
        painter.setPen(QPen(QColor(colors["accent" if selected else "border"]), 1))
        painter.drawRoundedRect(rect, 8, 8)
        if selected:
            painter.setBrush(QColor(colors["accent"]))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(QRectF(rect.x(), rect.center().y() - 11, 3, 22), 1.5, 1.5)

        kind = item.content_type
        glyph = {
            "email": "email",
            "text": "lines",
            "url": "link",
            "image": "image",
            "files": "folder",
            "markdown": "markdown",
        }.get(kind, "code")
        color = (
            TYPE_COLORS[kind]
            if self.theme == "dark"
            else {
                "text": "#3469ae",
                "email": "#02796a",
                "url": "#00776b",
                "files": "#95600e",
                "image": "#a13f83",
                "markdown": "#0067c0",
                "python": "#97540e",
                "javascript": "#966201",
            }.get(kind, "#6b49ba")
        )
        left, top, right = int(rect.left() + 13), int(rect.top() + 12), int(rect.right() - 12)
        square = 28 if self.grid_mode else 38
        y = top if self.grid_mode else int(rect.center().y() - square / 2)
        thumb = kind == "image" and item.thumbnail
        if thumb and not self.grid_mode:
            thumbnail_icon(item.thumbnail).paint(painter, left, y, square, square)
        else:
            tint = QColor(color)
            tint.setAlpha(34 if self.theme == "dark" else 24)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(tint)
            painter.drawRoundedRect(QRectF(left, y, square, square), 8, 8)
            pad = 5 if self.grid_mode else 8
            icon(glyph, color).paint(
                painter, left + pad, y + pad, square - pad * 2, square - pad * 2
            )

        def label(text, x, y, width, size, ink, bold=False):
            if width < 10:
                return
            font = QFont(option.font)
            font.setPixelSize(size)
            font.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Normal)
            painter.setFont(font)
            painter.setPen(QColor(ink))
            text = painter.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, int(width))
            painter.drawText(QRectF(x, y - 15, width, 30), Qt.AlignmentFlag.AlignVCenter, text)

        flags = right
        center = top + 14 if self.grid_mode else int(rect.center().y() - 11)
        if self.batch_mode:
            flags -= 16
            painter.setBrush(QColor(colors["accent" if selected else "card"]))
            painter.setPen(QPen(QColor(colors["accent" if selected else "muted"]), 1))
            painter.drawRoundedRect(QRectF(flags, center - 8, 16, 16), 4, 4)
            if selected:
                icon("check", colors["on_accent"]).paint(painter, flags + 1, center - 7, 14, 14)
            flags -= 6
        for enabled, mark, ink in (
            (item.has_password, "lock", colors["success"]),
            (item.is_pinned, "pin", colors["accent"]),
            (item.is_favorite, "star", "#f1bd52" if self.theme == "dark" else "#a45b00"),
        ):
            if enabled:
                flags -= 18
                icon(mark, ink).paint(painter, flags, center - 8, 16, 16)
        lines = [line.strip() for line in item.preview.splitlines() if line.strip()]
        title = lines[0] if lines else "…"
        if kind == "markdown":
            title = title.lstrip("# ") or title
        if item.title:
            title = item.title
            lines.insert(0, title)
        tag = tr("Text" if kind == "text" else TYPE_LABELS[kind])
        age = relative_time(item.updated_at)
        if self.grid_mode:
            label(tag, left + 34, center, flags - left - 34, 12, color, True)
            if thumb:
                thumbnail_icon(item.thumbnail).paint(painter, left, top + 34, right - left, 66)
            else:
                label(title, left, top + 52, right - left, self.font_size, colors["text"], True)
                if len(lines) > 1:
                    label(lines[1], left, top + 80, right - left, self.font_size, colors["muted"])
            label(age, left, rect.bottom() - 18, right - left, 12, colors["muted"])
        else:
            x = left + square + 12
            label(title, x, center, flags - x - 2, self.font_size + 1, colors["text"], True)
            info = tag + "  ·  " + age
            if item.title and len(lines) > 1:
                info = lines[1]
            elif right - x > 216 and kind not in {"files", "image"}:
                info += "  ·  " + tr("{count:,} characters", count=item.char_count)
            label(
                info,
                x,
                rect.center().y() + 12,
                right - x,
                max(12, self.font_size - 2),
                colors["muted"],
            )
        painter.restore()
