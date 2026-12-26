from datetime import datetime

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QFont, QTextBlockFormat, QTextCursor
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from clipvault.core import passwords
from clipvault.core.classifier import email_address
from clipvault.core.languages import CODE_LABELS
from clipvault.database.models import TYPE_LABELS, Clip
from clipvault.services.html_preview import static_html
from clipvault.services.markdown import MARKDOWN_FEATURES, LocalDocument
from clipvault.services.preview import PREVIEW_LIMIT
from clipvault.ui.controls import SingleLineLabel, colors
from clipvault.ui.dialog import ClipDialog
from clipvault.ui.i18n import tr
from clipvault.ui.icons import icon


class PreviewPanel(QWidget):
    copy_requested = Signal()
    edit_requested = Signal()
    password_edit_requested = Signal()
    password_copy_requested = Signal()
    email_copy_requested = Signal()
    favorite_requested = Signal()
    pin_requested = Signal()
    delete_requested = Signal()
    format_requested = Signal()
    open_url_requested = Signal()
    markdown_requested = Signal()
    markdown_copy_requested = Signal(str)
    language_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("preview")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setMinimumWidth(295)
        self.clip: Clip | None = None
        self.rendered = ""
        self.image = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 17, 18, 16)
        layout.setSpacing(8)
        title_row = QHBoxLayout()
        self.heading = QLabel("Preview")
        self.heading.setObjectName("sectionTitle")
        self.heading.setProperty("i18nSkip", True)
        title_row.addWidget(self.heading)
        title_row.addStretch()
        self.language = QComboBox()
        self.language.addItem("Auto detect", "auto")
        for kind, label in {"text": "TXT", **CODE_LABELS, "markdown": "Markdown"}.items():
            self.language.addItem(label, kind)
        self.language.setMaximumWidth(150)
        self.language.setAccessibleName(tr("Content language"))
        self.language.activated.connect(
            lambda: (
                self.language_requested.emit(self.language.currentData())
                if self.clip is not None
                else None
            )
        )
        layout.addLayout(title_row)
        metadata = QHBoxLayout()
        layout.addLayout(metadata)
        self.meta = QLabel("Select a clip to get started")
        self.meta.setObjectName("muted")
        self.meta.setWordWrap(True)
        self.meta.setProperty("i18nSkip", True)
        metadata.addWidget(self.meta, 1)
        metadata.addWidget(self.language)
        divider = QFrame()
        divider.setObjectName("divider")
        divider.setFixedHeight(1)
        layout.addWidget(divider)
        self.note_title = SingleLineLabel("noteTitle")
        layout.addWidget(self.note_title)
        self._create_account_panel(layout)
        self.empty_icon = QLabel()
        self.empty_icon.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom)
        layout.addWidget(self.empty_icon, 1)
        self.empty_text = QLabel("Select a clip to get started")
        self.empty_text.setObjectName("previewEmpty")
        self.empty_text.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        self.empty_text.setWordWrap(True)
        layout.addWidget(self.empty_text, 1)
        self.browser = QTextBrowser()
        self.browser.setOpenLinks(False)
        self.browser.setOpenExternalLinks(False)
        self.browser.setDocument(LocalDocument(self.browser))
        self.browser.setAccessibleName(tr("Preview"))
        layout.addWidget(self.browser, 1)
        self.image_view = QLabel()
        self.image_view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_view.setMinimumSize(0, 0)
        self.image_view.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.image_view.installEventFilter(self)
        layout.addWidget(self.image_view, 1)
        self.files_view = QListWidget()
        self.files_view.setWordWrap(True)
        layout.addWidget(self.files_view, 1)
        self.md_controls = QWidget()
        md_row = QHBoxLayout(self.md_controls)
        md_row.setContentsMargins(0, 0, 0, 0)
        self.md_view = QComboBox()
        self.md_view.addItem("Rendered", "rendered")
        self.md_view.addItem("Source", "source")
        self.md_view.setAccessibleName("Markdown preview mode")
        self.md_view.currentIndexChanged.connect(self._render)
        self.md_copy = QComboBox()
        self.md_copy.addItem("Copy Markdown", "markdown")
        self.md_copy.addItem("Copy plain text", "plain")
        self.md_copy.setAccessibleName("Markdown copy format")
        md_row.addWidget(self.md_view)
        md_row.addWidget(self.md_copy)
        layout.addWidget(self.md_controls)
        self.special = QPushButton()
        self.special.hide()
        layout.addWidget(self.special)
        self.special.clicked.connect(self._special_action)
        self.copy = QPushButton("Copy to clipboard")
        self.copy.setObjectName("primary")
        self.copy.clicked.connect(self._copy)
        actions = QHBoxLayout()
        actions.addWidget(self.copy, 1)
        actions.addWidget(self.password_copy, 1)
        layout.addLayout(actions)
        self.edit = QPushButton()
        self.edit.clicked.connect(self.edit_requested)
        self.favorite = QPushButton("Favorite")
        self.favorite.setCheckable(True)
        self.favorite.setProperty("i18nSkip", True)
        self.favorite.clicked.connect(self.favorite_requested)
        self.pin = QPushButton("Pin")
        self.pin.setCheckable(True)
        self.pin.setProperty("i18nSkip", True)
        self.pin.clicked.connect(self.pin_requested)
        self.details = QPushButton("Details")
        self.details.clicked.connect(self.show_details)
        self.delete = QPushButton("Delete")
        self.delete.setObjectName("danger")
        self.delete.clicked.connect(self.delete_requested)
        for button in (self.edit, self.favorite, self.pin, self.details, self.delete):
            button.setProperty("flatTool", True)
            button.setProperty("i18nSkip", True)
            button.setFixedSize(32, 32)
            button.setText("")
            title_row.addWidget(button)
        title_row.setSpacing(3)
        self.copy.setMinimumHeight(26)
        self.hint = QLabel("Enter to copy  ·  ↑↓ to browse")
        self.hint.setObjectName("status")
        self.hint.setProperty("i18nSkip", True)
        self.hint.setWordWrap(True)
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.hint)
        self.set_clip(None, "")

    def _create_account_panel(self, layout):
        self.account = QFrame()
        self.account.setObjectName("account")
        rows = QVBoxLayout(self.account)
        rows.setContentsMargins(12, 10, 12, 10)
        rows.setSpacing(9)
        self.address = SingleLineLabel("accountValue", Qt.TextElideMode.ElideMiddle)
        self.email_copy = QPushButton()
        self.email_copy.clicked.connect(self.email_copy_requested)
        self.password_copy = QPushButton()
        self.password_copy.clicked.connect(self.password_copy_requested)
        self.password_edit = QPushButton()
        self.password_edit.clicked.connect(self.password_edit_requested)
        for button in (self.email_copy, self.password_copy, self.password_edit):
            button.setObjectName("accountAction")
            button.setProperty("i18nSkip", True)
        self.mail_icon = QLabel()
        self.lock_icon = QLabel()
        mail = QHBoxLayout()
        mail.addWidget(self.mail_icon)
        mail.addWidget(self.address, 1)
        mail.addWidget(self.email_copy)
        rows.addLayout(mail)
        divider = QFrame()
        divider.setObjectName("divider")
        divider.setFixedHeight(1)
        rows.addWidget(divider)
        lock = QHBoxLayout()
        lock.addWidget(self.lock_icon)
        self.password_status = SingleLineLabel("muted")
        lock.addWidget(self.password_status, 1)
        lock.addWidget(self.password_edit)
        rows.addLayout(lock)
        self.password_copy.setObjectName("copySecret")
        layout.addWidget(self.account)
        self.account_space = QWidget()
        layout.addWidget(self.account_space, 1)

    def _set_account(self, clip):
        address = email_address(clip.content) if clip and clip.content_type == "email" else ""
        self.account.setVisible(bool(address))
        self.address.setText(address)
        standalone = bool(address and clip.content.strip() == address)
        self.account_space.setVisible(standalone)
        self.password_copy.setVisible(bool(address and clip.has_password))
        self.heading.setText(tr("Email" if address else "Preview"))
        self.hint.setText(tr("Enter to copy  ·  ↑↓ to browse"))
        if address:
            c = colors()
            self.mail_icon.setPixmap(icon("email", c["accent"]).pixmap(18, 18))
            self.lock_icon.setPixmap(icon("lock", c["accent"]).pixmap(18, 18))
            self.email_copy.setVisible(not standalone)
            self.email_copy.setText(tr("Copy email"))
            self.password_edit.setText(
                tr("Change password" if clip.has_password else "Add password")
            )
            self.password_edit.setToolTip(
                tr("Change password" if clip.has_password else "Add password")
            )
            self.password_edit.setAccessibleName(self.password_edit.toolTip())
            self.password_edit.setIcon(icon("edit" if clip.has_password else "add", c["text"]))
            self.password_copy.setText(tr("Copy password"))
            self.password_copy.setEnabled(passwords.available())
            self.password_edit.setEnabled(passwords.available() or clip.has_password)
            for button in (self.email_copy, self.password_copy):
                button.setIcon(icon("copy", c["text"]))
                button.setAccessibleName(button.text())
            if not passwords.available():
                status = "Windows only"
            elif clip.has_password:
                status = "Password encrypted"
            else:
                status = "No password saved"
            self.password_status.setText(tr(status))
            if clip.has_password:
                self.hint.setText(tr("Copied passwords clear after 30 seconds."))
            else:
                self.hint.setText(
                    tr(
                        "Passwords are protected by your Windows account."
                        if passwords.available()
                        else "Password storage requires Windows."
                    )
                )
        return standalone

    def update_icons(self):
        c = colors()
        self.copy.setIcon(icon("copy", c["on_accent"]))
        self.empty_icon.setPixmap(icon("clipboard", c["accent"], 54).pixmap(54, 54))
        for button, glyph, label in (
            (self.edit, "edit", "Edit clip"),
            (
                self.favorite,
                "star",
                "Remove from favorites" if self.favorite.isChecked() else "Favorite",
            ),
            (self.pin, "pin", "Unpin" if self.pin.isChecked() else "Pin"),
            (self.details, "info", "Details"),
            (self.delete, "trash", "Delete"),
        ):
            ink = (
                c["danger"]
                if glyph == "trash"
                else c["accent"]
                if button.isChecked()
                else c["text"]
            )
            button.setIcon(icon(glyph, ink))
            button.setToolTip(tr(label) + ("  ·  Ctrl+E" if button is self.edit else ""))
            button.setAccessibleName(tr(label))

    def begin_loading(self):
        self.clip = None
        self.setEnabled(False)

    def set_clip(self, clip: Clip | None, rendered: str, image=None):
        self.setEnabled(True)
        self.clip = clip
        self.rendered = rendered
        self.image = image
        standalone = self._set_account(clip)
        self.note_title.setText(clip.title if clip else "")
        self.note_title.setVisible(bool(clip and clip.title))
        self.edit.setVisible(clip is not None and clip.content_type not in {"files", "image"})
        self.image_view.setVisible(clip is not None and clip.content_type == "image")
        self.files_view.setVisible(clip is not None and clip.content_type == "files")
        self.browser.setVisible(
            clip is not None and not standalone and clip.content_type not in {"image", "files"}
        )
        self.empty_text.setVisible(clip is None)
        self.empty_icon.setVisible(clip is None)
        self.meta.setVisible(clip is not None and clip.content_type != "email")
        self.hint.setVisible(clip is not None)
        self.copy.setVisible(clip is not None)
        self._update_image()
        self.files_view.clear()
        if clip and clip.content_type == "files":
            for path in clip.content.splitlines():
                item = QListWidgetItem(icon("file"), path)
                item.setToolTip(path)
                self.files_view.addItem(item)
        for button in (self.copy, self.favorite, self.pin, self.details, self.delete):
            button.setEnabled(clip is not None)
        self.special.hide()
        copy_label = "Copy to clipboard"
        if standalone:
            copy_label = "Copy email"
        elif clip and clip.content_type == "files":
            copy_label = "Copy paths"
        elif clip and (clip.title or clip.content_type == "email"):
            copy_label = "Copy body"
        self.copy.setText(tr(copy_label))
        self.copy.setAccessibleName(self.copy.text())
        self.md_controls.setVisible(clip is not None and clip.content_type in {"markdown", "html"})
        self.md_copy.setVisible(clip is not None and clip.content_type == "markdown")
        self.language.setVisible(
            clip is not None and clip.content_type not in {"image", "files", "url", "email"}
        )
        self.language.setEnabled(clip is not None)
        if clip is not None:
            self.language.setCurrentIndex(self.language.findData(clip.content_type))
        if clip is None:
            self.browser.clear()
            self.favorite.setChecked(False)
            self.pin.setChecked(False)
            self.update_icons()
            return
        self.meta.setText(
            tr("{count:,} characters", count=len(clip.content))
            + " · "
            + f"{datetime.fromisoformat(clip.updated_at).astimezone():%m/%d %H:%M}"
        )
        if clip.content_type == "image":
            self.meta.setText(clip.content)
        self._render()
        self.favorite.setChecked(clip.is_favorite)
        self.pin.setChecked(clip.is_pinned)
        self.update_icons()
        if clip.content_type == "json":
            self.special.setText(tr("Format JSON & copy"))
            self.special.setIcon(icon("code"))
            self.special.show()
        elif clip.content_type == "url":
            self.special.setText(tr("Open in browser"))
            self.special.setIcon(icon("external"))
            self.special.show()
        elif clip.content_type == "text":
            self.special.setText(tr("Preview as Markdown"))
            self.special.setIcon(icon("code"))
            self.special.show()
        self.special.setAccessibleName(self.special.text())

    def _render(self):
        if self.clip is None:
            return
        if self.clip.content_type == "markdown" and self.md_view.currentData() == "rendered":
            self.browser.document().setDefaultStyleSheet(
                "h1 {font-size:23px;} h2 {font-size:19px;} "
                "pre, code {font-family:Consolas,monospace;} "
                "table {border-collapse:collapse;} td, th {padding:6px;}"
            )
            self.browser.document().setMarkdown(
                self.clip.content[:PREVIEW_LIMIT], MARKDOWN_FEATURES
            )
            # Qt Markdown defaults have no paragraph spacing on some Windows fonts.
            document = self.browser.document()
            block = document.firstBlock()
            while block.isValid() and block.blockNumber() < 350:
                if not block.blockFormat().nonBreakableLines():
                    fmt = QTextBlockFormat()
                    fmt.setBottomMargin(10 if block.blockFormat().headingLevel() else 6)
                    QTextCursor(block).mergeBlockFormat(fmt)
                block = block.next()
            self.browser.setToolTip(tr("Markdown preview does not load images or open links."))
        elif self.clip.content_type == "html" and self.md_view.currentData() == "rendered":
            self.browser.document().setDefaultStyleSheet("")
            self.browser.setHtml(static_html(self.clip.content[:PREVIEW_LIMIT]))
            self.browser.setToolTip(
                tr(
                    "Static HTML: scripts and external resources are disabled. "
                    "CSS support is Qt rich text, not a web browser."
                )
            )
        else:
            self.browser.setHtml(self.rendered)
            self.browser.setToolTip("")
        if len(self.clip.content) > PREVIEW_LIMIT:
            self.meta.setText(
                tr("{count:,} characters", count=len(self.clip.content))
                + f" · {PREVIEW_LIMIT:,} / {len(self.clip.content):,}"
            )

    def _update_image(self):
        if self.image is not None and not self.image.isNull():
            from PySide6.QtGui import QPixmap

            self.image_view.setPixmap(
                QPixmap.fromImage(self.image).scaled(
                    self.image_view.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        else:
            self.image_view.clear()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_image()

    def eventFilter(self, watched, event):
        if watched is self.image_view and event.type() == QEvent.Type.Resize:
            self._update_image()
        return super().eventFilter(watched, event)

    def _copy(self):
        if (
            self.clip
            and self.clip.content_type == "email"
            and self.clip.content.strip() == self.address.text()
        ):
            self.email_copy_requested.emit()
        elif self.clip and self.clip.content_type == "markdown":
            self.markdown_copy_requested.emit(self.md_copy.currentData())
        else:
            self.copy_requested.emit()

    def _special_action(self):
        if self.clip and self.clip.content_type == "json":
            self.format_requested.emit()
        elif self.clip and self.clip.content_type == "url":
            self.open_url_requested.emit()
        elif self.clip and self.clip.content_type == "text":
            self.markdown_requested.emit()

    def show_details(self):
        if self.clip is None:
            return
        clip = self.clip
        dialog = ClipDialog(self, tr("Clip details — ClipVault"), "info")
        dialog.setMinimumSize(420, 320)
        dialog.resize(740, 540)
        layout = dialog.body
        if clip.title:
            title = QLabel()
            title.setTextFormat(Qt.TextFormat.PlainText)
            title.setText(clip.title)
            title.setWordWrap(True)
            title.setObjectName("sectionTitle")
            layout.addWidget(title)
        details = QLabel(
            tr(TYPE_LABELS[clip.content_type])
            + " · "
            + tr("{count:,} characters", count=len(clip.content))
            + "\n"
            + tr(
                "Created: {date}",
                date=f"{datetime.fromisoformat(clip.created_at).astimezone():%Y-%m-%d %H:%M:%S}",
            )
            + "\n"
            + tr(
                "Last copied: {date}",
                date=f"{datetime.fromisoformat(clip.updated_at).astimezone():%Y-%m-%d %H:%M:%S}",
            )
        )
        details.setObjectName("muted")
        layout.addWidget(details)
        full_text = QPlainTextEdit()
        full_text.setReadOnly(True)
        full_text.setFont(QFont("Consolas", 11))
        full_text.setPlainText(clip.content)
        layout.addWidget(full_text)
        close = QPushButton(tr("Close"))
        close.clicked.connect(dialog.accept)
        layout.addWidget(close)
        dialog.exec()
        dialog.deleteLater()
