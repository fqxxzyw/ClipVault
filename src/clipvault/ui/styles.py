from PySide6.QtGui import QColor, QPalette

from clipvault.core.languages import CODE_TYPES
from clipvault.utils.paths import resource_path

PALETTES = {
    "dark": {
        "bg": "#202329",
        "sidebar": "#191d23",
        "panel": "#2b2f36",
        "card": "#2b2f36",
        "border": "#3c424b",
        "text": "#f2f2f4",
        "muted": "#b2b5bf",
        "accent": "#76c6ff",
        "selected": "#203f57",
        "hover": "#363d46",
        "input": "#2b2f36",
        "danger": "#ff919e",
        "success": "#79d7ad",
        "on_accent": "#0d2030",
    },
    "light": {
        "bg": "#f5f7fa",
        "sidebar": "#eaf0f7",
        "panel": "#ffffff",
        "card": "#ffffff",
        "border": "#dde3eb",
        "text": "#192435",
        "muted": "#58677a",
        "accent": "#0067c0",
        "selected": "#e1f0ff",
        "hover": "#edf3fa",
        "input": "#ffffff",
        "danger": "#bb2436",
        "success": "#087752",
        "on_accent": "#ffffff",
    },
}
TYPE_COLORS = {
    "email": "#66d7c0",
    "text": "#8d9fbd",
    "url": "#59c7bf",
    "python": "#f1c16d",
    "javascript": "#d9be62",
    "json": "#a899ff",
    "shell": "#7cc795",
    "sql": "#75b8f0",
    "markdown": "#87b8ff",
    "image": "#e4a4e6",
    "files": "#8ec8ad",
}


TYPE_COLORS.update({kind: "#9ab8fa" for kind in CODE_TYPES if kind not in TYPE_COLORS})


def apply_theme(application, theme: str, font_size: int):
    c = PALETTES[theme]
    check_icon = resource_path(
        "check-dark.svg" if theme == "dark" else "check-white.svg"
    ).as_posix()
    palette = QPalette()
    application.setProperty("clipTheme", theme)
    for role, color in (
        (QPalette.ColorRole.Window, c["bg"]),
        (QPalette.ColorRole.WindowText, c["text"]),
        (QPalette.ColorRole.Base, c["panel"]),
        (QPalette.ColorRole.Text, c["text"]),
        (QPalette.ColorRole.Button, c["card"]),
        (QPalette.ColorRole.ButtonText, c["text"]),
        (QPalette.ColorRole.Highlight, c["selected"]),
        (QPalette.ColorRole.HighlightedText, c["text"]),
        (QPalette.ColorRole.PlaceholderText, c["muted"]),
        (QPalette.ColorRole.ToolTipBase, c["card"]),
        (QPalette.ColorRole.ToolTipText, c["text"]),
    ):
        palette.setColor(role, QColor(color))
    application.setPalette(palette)
    application.setStyleSheet(f"""
        QWidget {{ font-family: 'Segoe UI Variable Text', 'Segoe UI', 'Microsoft YaHei UI', 'Noto Sans CJK SC', 'Noto Sans', sans-serif; font-size: {font_size}px;
                   color: {c["text"]}; }}
        QMainWindow, QDialog {{ background: {c["bg"]}; }}
        QDialog#clipDialog {{ background: {c["bg"]}; border: 0; }}
        QLabel#dialogTitle {{ font-size: {max(18, font_size + 4)}px; font-weight: 600; }}
        QLabel#fieldLabel {{ font-weight: 600; }}
        QLineEdit#entryTitle {{ font-size: {font_size + 3}px; font-weight: 600; padding: 9px 12px; }}
        QLineEdit#entryTitle:focus {{ border-bottom-color: {c["accent"]}; }}
        QLabel#accountLabel {{ color: {c["accent"]}; font-weight: 600; }}
        QFrame#account {{ background: {c["bg"]}; border-radius: 8px; }}
        QLabel#noteTitle {{ font-size: {font_size + 6}px; font-weight: 600; }}
        QLabel#accountValue {{ font-size: {font_size + 2}px; font-weight: 600; }}
        QPushButton#accountAction {{ padding: 5px 8px; font-size: {min(font_size, 14)}px; }}
        QPushButton#copySecret {{ padding: 7px 8px; border-color: {c["accent"]}; font-weight: 600; }}
        QPushButton#copySecret:hover {{ background: {c["selected"]}; }}
        QPushButton#accountAction:hover {{ border-color: {c["accent"]}; color: {c["accent"]}; }}
        QWidget#root {{ background: {c["bg"]}; border: 0; }}
        QWidget#workspace {{ background: transparent; }}
        QWidget#miniWindow, QWidget#miniHeader {{ background: transparent; }}
        QLabel#miniTitle {{ font-size: 12px; color: {c["muted"]}; font-weight: 600; }}
        QLineEdit QToolButton {{ background: transparent; border: 0; padding: 0; min-height: 0; }}
        QToolButton#miniTool {{ background: transparent; border: 0; border-radius: 8px; padding: 3px; min-height: 0; }}
        QToolButton#miniTool:hover {{ background: {c["selected"]}; }}
        QToolButton#miniTool:checked {{ background: {c["selected"]}; border: 1px solid {c["accent"]}; }}
        QWidget#sidebar {{ background: {c["sidebar"]}; border: 0; }}
        QLabel#brand {{ font-size: 20px; font-weight: 700; }}
        QLabel#heading {{ font-size: 27px; font-weight: 600; }}
        QLabel#metric {{ font-size: 26px; font-weight: 600; }}
        QLabel#group {{ font-size: 12px; font-weight: 600; color: {c["muted"]}; }}
        QLabel#status[active="true"] {{ color: {c["success"]}; }}
        QWidget#workspace {{ border-left: 1px solid {c["border"]}; }}
        QWidget#scrollBody {{ background: {c["bg"]}; }}
        QFrame#divider {{ background: {c["border"]}; border: 0; }}
        QFrame#commands {{ background: {c["panel"]}; border: 1px solid {c["border"]}; border-radius: 8px; }}
        QPushButton[flatTool="true"] {{ min-height: 0; background: transparent; border-color: transparent; padding: 5px; }}
        QPushButton[flatTool="true"]:hover {{ background: {c["hover"]}; }}
        QPushButton[flatTool="true"]:checked {{ background: {c["selected"]}; color: {c["accent"]}; }}
        QPushButton[flatTool="true"]:focus {{ border-color: {c["accent"]}; }}
        QPushButton[flatTool="true"]:pressed {{ background: {c["border"]}; }}
        QLabel#previewEmpty {{ color: {c["muted"]}; padding: 12px; }}
        QWidget#draftPane {{ background: {c["panel"]}; border: 1px solid {c["border"]}; border-radius: 8px; }}
        QListWidget::item {{ padding: 9px; border-radius: 5px; }}
        QListWidget::item:hover {{ background: {c["hover"]}; }}
        QListWidget::item:selected {{ background: {c["selected"]}; color: {c["text"]}; }}
        QLabel#sectionTitle {{ font-size: 16px; font-weight: 600; }}
        QLabel#muted, QLabel#subtitle {{ color: {c["muted"]}; }}
        QLabel#subtitle {{ font-size: {font_size}px; }}
        QLabel#eyebrow {{ color: {c["muted"]}; font-size: 10px; font-weight: 600; }}
        QLabel#badge {{ background: {c["selected"]}; color: {c["accent"]}; border-radius: 5px;
                        padding: 4px 7px; font-size: 11px; }}
        QFrame#privacyCard {{ background: {c["panel"]}; border: 1px solid {c["border"]};
                             border-radius: 8px; }}
        QPushButton, QToolButton {{ background: {c["card"]}; border: 1px solid {c["border"]};
                                  border-radius: 5px; padding: 7px 12px; min-height: 18px; }}
        QPushButton:hover, QToolButton:hover {{ background: {c["hover"]}; border-color: {c["muted"]}; }}
        QPushButton:pressed, QToolButton:pressed {{ background: {c["selected"]}; border-color: {c["accent"]}; }}
        QPushButton:focus, QToolButton:focus, QComboBox:focus, QSpinBox:focus {{ border: 1px solid {c["accent"]}; }}
        QPushButton:checked {{ background: {c["selected"]}; color: {c["accent"]}; }}
        QPushButton:disabled, QToolButton:disabled {{ color: {c["muted"]}; }}
        QPushButton#primary {{ background: {c["accent"]}; border: 1px solid transparent; color: {c["on_accent"]};
                               font-weight: 600; padding: 7px 15px; }}
        QPushButton#primary:hover {{ background: {"#98d5ff" if theme == "dark" else "#1474c6"}; }}
        QPushButton#primary:focus {{ border: 1px solid {c["text"]}; }}
        QPushButton#primary:pressed {{ background: {"#57aadf" if theme == "dark" else "#00559d"}; }}
        QPushButton#primary:disabled {{ background: {c["border"]}; color: {c["muted"]}; }}
        QPushButton#danger {{ color: {c["danger"]}; }}
        QLineEdit, QComboBox, QDateEdit, QSpinBox, QKeySequenceEdit {{ background: {c["input"]};
            border: 1px solid {c["border"]}; border-radius: 5px; padding: 7px 10px; border-bottom: 2px solid {c["border"]}; selection-background-color: {c["selected"]}; }}
        QLineEdit:focus, QKeySequenceEdit:focus {{ border-bottom-color: {c["accent"]}; }}
        QSpinBox::up-button, QSpinBox::down-button {{ width: 25px; border: 0; }}
        QSpinBox::up-arrow {{ image: url("{resource_path("up-" + theme + ".svg").as_posix()}"); width: 11px; height: 11px; }}
        QSpinBox::down-arrow {{ image: url("{resource_path("chevron-" + theme + ".svg").as_posix()}"); width: 11px; height: 11px; }}
        QComboBox {{ padding-right: 26px; }}
        QComboBox::drop-down {{ border: 0; width: 25px; }}
        QComboBox::down-arrow {{ image: url("{resource_path("chevron-" + theme + ".svg").as_posix()}"); width: 12px; height: 12px; }}
        QComboBox QAbstractItemView::item {{ padding: 5px 8px; }}
        QComboBox QAbstractItemView {{ background: {c["card"]}; selection-background-color: {c["selected"]}; }}
        QListView, QListWidget {{ background: transparent; border: 0; outline: 0; }}
        QWidget#preview {{ background: {c["panel"]}; border: 1px solid {c["border"]}; border-radius: 8px; }}
        QTextBrowser, QPlainTextEdit {{ background: {c["panel"]}; border: 0; padding: 4px; }}
        QPlainTextEdit#manualEditor {{ border: 1px solid {c["border"]}; border-radius: 6px; padding: 10px; }}
        QPlainTextEdit#manualEditor:focus {{ border-color: {c["accent"]}; }}
        QLabel#manualError {{ color: {c["danger"]}; }}
        QSplitter::handle {{ background: transparent; width: 14px; }}
        QStatusBar {{ background: {c["bg"]}; border: 0; border-top: 1px solid {c["border"]};
                     color: {c["muted"]}; font-size: 11px; padding: 4px 14px; }}
        QStatusBar::item {{ border: 0; }}
        QLabel#status {{ color: {c["muted"]}; font-size: 12px; }}
        QLabel#toast {{ background: {c["text"]}; color: {c["bg"]}; border-radius: 7px; padding: 7px 12px; }}
        QLabel#notice {{ background: {c["selected"]}; color: {c["accent"]}; border-radius: 10px;
                         padding: 8px 12px; }}
        QScrollBar:vertical {{ background: transparent; width: 6px; margin: 0; }}
        QScrollBar::handle:vertical {{ background: {c["border"]}; border-radius: 3px; min-height: 25px; }}
        QScrollBar::handle:vertical:hover {{ background: {c["muted"]}; }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
        QScrollBar:horizontal {{ height: 6px; background: transparent; }}
        QScrollBar::handle:horizontal {{ background: {c["border"]}; border-radius: 3px; }}
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
        QCheckBox {{ spacing: 9px; }}
        QCheckBox:focus {{ color: {c["accent"]}; }}
        QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px; border: 1px solid {c["muted"]}; }}
        QCheckBox::indicator:checked {{ background: {c["accent"]}; border: 1px solid {c["accent"]}; image: url("{check_icon}"); }}
        QSlider::groove:horizontal {{ height: 4px; background: {c["border"]}; border-radius: 2px; }}
        QSlider::sub-page:horizontal {{ background: {c["accent"]}; border-radius: 2px; }}
        QSlider::handle:horizontal {{ background: {c["accent"]}; width: 14px; margin: -5px 0; border-radius: 10px; }}
        QScrollArea {{ border: 0; background: transparent; }}
        QMenu {{ background: {c["panel"]}; border: 1px solid {c["border"]}; padding: 5px; }}
        QMenu::item {{ padding: 7px 20px; border-radius: 4px; }}
        QMenu::item:selected {{ background: {c["selected"]}; }}
        QToolTip {{ background: {c["card"]}; border: 1px solid {c["border"]}; padding: 5px; }}
    """)
