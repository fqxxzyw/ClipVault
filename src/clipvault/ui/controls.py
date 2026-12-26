"""Small Fluent controls with native Qt keyboard and accessibility behavior."""

from html import escape

from PySide6.QtCore import QEasingCurve, QRectF, QSize, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QApplication, QCheckBox, QLabel, QSizePolicy, QToolButton

from clipvault.ui.icons import icon
from clipvault.ui.motion import system_reduces_motion
from clipvault.ui.styles import PALETTES


def colors():
    return PALETTES[QApplication.instance().property("clipTheme") or "light"]


def animate(widget, target):
    animation = widget.animation
    animation.stop()
    if (
        not widget.isVisible()
        or QApplication.instance().property("reduceMotion")
        or system_reduces_motion()
    ):
        widget.progress = target
        widget.update()
        return
    animation.setStartValue(widget.progress)
    animation.setEndValue(target)
    animation.start()


def setup_animation(widget):
    widget.progress = 0.0
    widget.animation = QVariantAnimation(widget)
    widget.animation.setDuration(155)
    widget.animation.setEasingCurve(QEasingCurve.Type.OutCubic)

    def frame(value):
        widget.progress = value
        widget.update()

    widget.animation.valueChanged.connect(frame)


class NavButton(QToolButton):
    def __init__(self, glyph, title):
        super().__init__()
        self.glyph = glyph
        self.setText(title)
        self.setCheckable(True)
        self.setFixedHeight(40)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        setup_animation(self)
        self.toggled.connect(lambda on: animate(self, 1.0 if on else 0.0))

    def sizeHint(self):
        return QSize(145, 40)

    def enterEvent(self, event):
        if not self.isChecked():
            animate(self, 0.52)
        super().enterEvent(event)

    def leaveEvent(self, event):
        if not self.isChecked():
            animate(self, 0.0)
        super().leaveEvent(event)

    def paintEvent(self, event):
        c = colors()
        active = self.isChecked()
        ink = c["accent"] if active else c["text"]
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            fill = QColor(c["selected"] if active else c["card"])
            fill.setAlphaF(1.0 if self.isDown() else self.progress)
            p.setBrush(fill)
            p.setPen(QPen(QColor(ink)) if self.hasFocus() else Qt.PenStyle.NoPen)
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 6, 6)
            if active:
                h = 18 * self.progress
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(ink))
                p.drawRoundedRect(QRectF(1, 20 - h / 2, 3, h), 1.5, 1.5)
            icon(self.glyph, ink).paint(p, 14, 10, 20, 20)
            font = self.font()
            font.setWeight(font.Weight.DemiBold if active else font.Weight.Normal)
            p.setFont(font)
            p.setPen(QColor(ink))
            text = p.fontMetrics().elidedText(
                self.text(), Qt.TextElideMode.ElideRight, self.width() - 50
            )
            p.drawText(self.rect().adjusted(46, 0, -4, 0), Qt.AlignmentFlag.AlignVCenter, text)


class Toggle(QCheckBox):
    def __init__(self, label):
        super().__init__(label)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        setup_animation(self)
        self.toggled.connect(lambda on: animate(self, float(on)))

    def sizeHint(self):
        return QSize(
            self.fontMetrics().horizontalAdvance(self.text()) + 58,
            max(32, self.fontMetrics().height() + 8),
        )

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        c = colors()
        active = self.isChecked()
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            if not self.isEnabled():
                p.setOpacity(0.48)
            y = self.height() / 2
            track = QRectF(2, y - 10, 40, 20)
            p.setPen(QPen(QColor(c["accent"] if active else c["muted"]), 1))
            p.setBrush(
                QColor(c["accent"] if active else c["hover"] if self.underMouse() else c["panel"])
            )
            p.drawRoundedRect(track, 10, 10)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(c["on_accent"] if active else c["muted"]))
            r = 7 if self.underMouse() else 6
            p.drawEllipse(QRectF(12 + 20 * self.progress - r, y - r, r * 2, r * 2))
            p.setPen(QColor(c["text"]))
            p.drawText(
                self.rect().adjusted(54, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, self.text()
            )
            if self.hasFocus():
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(track.adjusted(-2, -2, 2, 2), 12, 12)


class SingleLineLabel(QLabel):
    """Display a long title/address without forcing neighbouring controls off-screen."""

    def __init__(self, name, mode=Qt.TextElideMode.ElideRight):
        super().__init__()
        self.setObjectName(name)
        self.setProperty("i18nSkip", True)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.mode = mode

    def setText(self, value):
        super().setText(value)
        self.setToolTip(f"<qt>{escape(value)}</qt>" if value else "")

    def paintEvent(self, event):
        if self.fontMetrics().horizontalAdvance(self.text()) <= self.width():
            return super().paintEvent(event)
        with QPainter(self) as painter:
            painter.setPen(self.palette().windowText().color())
            text = self.fontMetrics().elidedText(self.text(), self.mode, self.width())
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignVCenter, text)
