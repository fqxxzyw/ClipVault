"""Create and edit clips. Only protected password bytes cross the worker boundary."""

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from clipvault.core import passwords
from clipvault.core.classifier import classify, email_address
from clipvault.core.privacy import sensitive_reason, validate_capture
from clipvault.database.models import MAX_TEXT_LENGTH, MAX_TITLE_LENGTH, Clip, ManualEntry
from clipvault.ui.controls import SingleLineLabel, colors
from clipvault.ui.dialog import ClipDialog
from clipvault.ui.i18n import tr
from clipvault.ui.icons import icon


class ManualEntryDialog(ClipDialog):
    save_requested = Signal(object, bool)
    password_focus = Signal(bool)

    def __init__(self, parent=None, clip: Clip | None = None, *, email_mode=False):
        caption = "Edit clip" if clip else "New email" if email_mode else "New clip"
        super().__init__(parent, tr(caption), "email" if email_mode else "edit")
        self.resize(600, 530 if not email_mode else 560)
        self.clip = clip
        self._busy = False
        self._email_mode = email_mode
        self._saved_password = bool(clip and clip.has_password)
        self._address = ""
        self._original_address = email_address(clip.content) if clip else ""
        self.title = QLineEdit()
        self.title.setObjectName("entryTitle")
        self.title.setAccessibleName(tr("Title"))
        self.title.setPlaceholderText(tr("Title (optional)"))
        self.title.setMaxLength(MAX_TITLE_LENGTH)
        self.body.addWidget(self.title)

        info = QHBoxLayout()
        self.body_label = QLabel(tr("Body"))
        self.body_label.setObjectName("fieldLabel")
        info.addWidget(self.body_label)
        info.addStretch()
        self.counter = QLabel()
        self.counter.setObjectName("status")
        info.addWidget(self.counter)
        self.body.addLayout(info)
        self.editor = QPlainTextEdit()
        self.editor.setObjectName("manualEditor")
        self.editor.setPlaceholderText(
            tr(
                "Enter an email address…"
                if email_mode
                else "Write or paste text or an email address…"
            )
        )
        self.editor.setAccessibleName(tr("Body"))
        self.editor.setTabChangesFocus(True)
        self.editor.setMinimumHeight(82)
        self.body.addWidget(self.editor, 1)

        self.account = QWidget()
        section = QVBoxLayout(self.account)
        section.setSpacing(7)
        section.setContentsMargins(0, 0, 0, 0)
        account_header = QHBoxLayout()
        self.account_label = SingleLineLabel("accountLabel")
        account_header.addWidget(self.account_label, 1)
        self.remove_password = QCheckBox(tr("Remove password on save"))
        self.remove_password.setVisible(self._saved_password)
        account_header.addWidget(self.remove_password)
        section.addLayout(account_header)
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setInputMethodHints(
            Qt.InputMethodHint.ImhHiddenText
            | Qt.InputMethodHint.ImhSensitiveData
            | Qt.InputMethodHint.ImhNoPredictiveText
        )
        self.password.setAccessibleName(tr("Password"))
        self.password.addAction(
            icon("lock", colors()["muted"]), QLineEdit.ActionPosition.LeadingPosition
        )
        self.password.setPlaceholderText(
            tr(
                "New password (leave blank to keep)"
                if self._saved_password
                else "Password (optional)"
            )
        )
        self.password.installEventFilter(self)
        section.addWidget(self.password)
        self.body.addWidget(self.account)

        self.hint = QLabel()
        self.hint.setObjectName("status")
        self.hint.setWordWrap(True)
        self.body.addWidget(self.hint)
        self.error = QLabel()
        self.error.setObjectName("manualError")
        self.error.setWordWrap(True)
        self.error.hide()
        self.body.addWidget(self.error)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.favorite = QCheckBox(tr("Favorite"))
        self.favorite.setToolTip(tr("Add to Favorites and protect from automatic cleanup"))
        self.favorite.setChecked(clip.is_favorite if clip else True)
        buttons.addWidget(self.favorite)
        buttons.addStretch()
        self.cancel = QPushButton(tr("Cancel"))
        self.cancel.setProperty("flatTool", True)
        self.cancel.clicked.connect(self.reject)
        self.save_copy = QPushButton(tr("Save and copy"))
        self.save_copy.setToolTip(tr("Copy the body only") + "  ·  Ctrl+Enter")
        self.save_copy.clicked.connect(lambda: self._submit(True))
        self.save = QPushButton(tr("Save"))
        self.save.setObjectName("primary")
        self.save.setToolTip(tr("Save") + "  ·  Ctrl+S")
        self.save.clicked.connect(lambda: self._submit(False))
        for button in (self.cancel, self.save_copy, self.save):
            button.setAutoDefault(False)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            buttons.addWidget(button)
        self.body.addLayout(buttons)
        buttons.addStrut(max(self.save.sizeHint().height(), self.save_copy.sizeHint().height()))

        if clip:
            self.title.setText(clip.title)
            self.editor.setPlainText(clip.content)
        self.title.returnPressed.connect(self.editor.setFocus)
        self.password.returnPressed.connect(lambda: self._submit(False))
        self.editor.textChanged.connect(self._detect)
        self.title.textChanged.connect(self._validate)
        self.password.textChanged.connect(self._validate)
        self.remove_password.toggled.connect(self._toggle_removal)
        for key, button in (
            ("Ctrl+S", self.save),
            ("Ctrl+Return", self.save_copy),
            ("Ctrl+Enter", self.save_copy),
        ):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.activated.connect(button.click)
        self._detect()
        self.title.setFocus()

    def eventFilter(self, watched, event):
        if watched is getattr(self, "password", None):
            if event.type() == QEvent.Type.FocusIn:
                self.password_focus.emit(True)
            elif (
                event.type() == QEvent.Type.FocusOut
                and event.reason() != Qt.FocusReason.ActiveWindowFocusReason
            ):
                self.password_focus.emit(False)
        return super().eventFilter(watched, event)

    def _toggle_removal(self):
        self.password.clear()
        self._validate()

    def _detect(self):
        text = self.editor.toPlainText()
        address = email_address(text) if len(text) <= MAX_TEXT_LENGTH else ""
        if address:
            kind = (
                self.clip.content_type
                if self.clip and self.clip.content == text
                else classify(text)
            )
            if kind != "email":
                address = ""
        if address != self._address:
            self._address = address
            self.password.clear()
        self._validate()

    def _validate(self):
        text = self.editor.toPlainText()
        decision = validate_capture(text, filter_sensitive=False)
        self.counter.setText(
            tr("{count:,} / {limit:,} characters", count=len(text), limit=MAX_TEXT_LENGTH)
        )
        account = bool(self._address or self._saved_password or self._email_mode)
        self.account.setVisible(account)
        self.account_label.setText(
            tr("Email password")
            if self._saved_password or not self._address
            else tr("Email password") + "   ·   " + self._address
        )
        self.body_label.setText(tr("Email address" if self._email_mode else "Body"))
        removing = self.remove_password.isChecked()
        changed = self._saved_password and self._original_address != self._address
        self.password.setEnabled(
            bool(self._address)
            and passwords.available()
            and not (self._busy or removing or changed)
        )
        if not account:
            message = "Title and body are unencrypted. Enter passwords in the separate field."
        elif not passwords.available():
            message = "Password storage requires Windows. Title and body are unencrypted."
        else:
            message = "Windows encrypts only the password. Only the body is copied."
        self.hint.setText(tr(message))
        error = ""
        if decision.reason == "too_long":
            error = "Text exceeds the 100,000 character limit."
        elif decision.reason == "invalid_text":
            error = "Text contains invalid characters."
        elif any(
            sensitive_reason(field) == "password_field" for field in (text, self.title.text())
        ):
            error = "Move the password out of the title or body and into the password field."
        elif changed and not removing:
            error = "Remove the saved password before changing the email address."
        elif self._email_mode and text.strip() and not self._address:
            error = "Enter one valid email address."
        self.show_error(tr(error) if error else "")
        enabled = decision.allowed and not (error or self._busy)
        self.save.setEnabled(enabled)
        self.save_copy.setEnabled(enabled)

    def _submit(self, copy_after):
        if self._busy or not self.save.isEnabled():
            return
        protected = None
        if self.password.text():
            try:
                protected = passwords.protect(self.password.text(), self._address)
            except passwords.PasswordError:
                self.show_error(tr("Windows could not encrypt this password. Nothing was saved."))
                return
        entry = ManualEntry(
            self.editor.toPlainText(),
            self.favorite.isChecked(),
            self.title.text().strip(),
            self.clip.id if self.clip else None,
            protected,
            self.remove_password.isChecked(),
        )
        self.set_busy(True)
        self.save_requested.emit(entry, copy_after)

    def set_busy(self, busy):
        self._busy = busy
        for widget in (
            self.editor,
            self.title,
            self.favorite,
            self.cancel,
            self.close_button,
            self.remove_password,
        ):
            widget.setEnabled(not busy)
        self._validate()

    def show_error(self, message):
        self.error.setText(message)
        self.error.setVisible(bool(message))
        # Both the password section and wrapped validation text can appear while typing.
        width = max(470, self.minimumSizeHint().width())
        self.setMinimumSize(width, max(420, self.body.minimumHeightForWidth(width)))

    def reject(self):
        if not self._busy:
            super().reject()
