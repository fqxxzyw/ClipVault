"""A single themed caption for clip windows, including the native Windows frame."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from clipvault.ui.controls import colors
from clipvault.ui.i18n import tr
from clipvault.ui.icons import icon
from clipvault.ui.windows_frame import apply_windows_frame, resize_hit


class ClipDialog(QDialog):
    def __init__(self, parent, title, glyph):
        super().__init__(parent, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setObjectName("clipDialog")
        self.setWindowTitle(title)
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(24, 14, 24, 22)
        self.body.setSpacing(12)
        header = QHBoxLayout()
        header.setSpacing(8)
        emblem = QLabel()
        emblem.setPixmap(icon(glyph, colors()["accent"]).pixmap(22, 22))
        header.addWidget(emblem)
        self.caption = QLabel(title)
        self.caption.setObjectName("dialogTitle")
        header.addWidget(self.caption, 1)
        self.expand_button = QPushButton()
        self.close_button = QPushButton()
        for button, action in (
            (self.expand_button, self.toggle_size),
            (self.close_button, self.reject),
        ):
            button.setFixedSize(32, 32)
            button.setAutoDefault(False)
            button.setProperty("flatTool", True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(action)
            header.addWidget(button)
        self.close_button.setIcon(icon("close", colors()["text"]))
        self.close_button.setToolTip(tr("Close"))
        self.close_button.setAccessibleName(tr("Close"))
        self.body.addLayout(header)
        self._update_caption()

    def _update_caption(self):
        action = "Restore" if self.isMaximized() else "Maximize"
        self.expand_button.setIcon(icon(action.lower(), colors()["muted"]))
        self.expand_button.setToolTip(tr(action))
        self.expand_button.setAccessibleName(tr(action))

    def toggle_size(self):
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()
        self._update_caption()

    def showEvent(self, event):
        super().showEvent(event)
        apply_windows_frame(self, dark=QApplication.instance().property("clipTheme") == "dark")
        self._update_caption()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() < 52:
            self.windowHandle().startSystemMove()
            return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() < 52:
            self.toggle_size()
            return
        super().mouseDoubleClickEvent(event)

    def nativeEvent(self, event_type, message):
        if QApplication.platformName() == "windows" and not self.isMaximized():
            hit = resize_hit(message, self.devicePixelRatioF())
            if hit:
                return True, hit
        return super().nativeEvent(event_type, message)
