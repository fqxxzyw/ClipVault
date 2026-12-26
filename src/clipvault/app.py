import sys
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from PySide6.QtCore import QItemSelectionModel, QObject, Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QDesktopServices, QIcon
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from clipvault.core import passwords
from clipvault.core.batch import prepare_batch
from clipvault.core.browser_bridge import BrowserBridge, pairing_token
from clipvault.core.classifier import email_address, is_web_url
from clipvault.core.clipboard import ClipboardMonitor, ClipboardUnavailable, QtClipboardBackend
from clipvault.core.hotkeys import HotkeyError, HotkeyManager, parse_hotkey
from clipvault.services.database import DatabaseService
from clipvault.ui.i18n import tr, translate_widgets
from clipvault.ui.main_window import CLIP_SCOPES, MainWindow
from clipvault.ui.manual_entry import ManualEntryDialog
from clipvault.ui.mini_window import MiniWindow
from clipvault.ui.styles import apply_theme
from clipvault.utils.paths import resource_path
from clipvault.utils.settings import Settings, SettingsError, SettingsStore
from clipvault.utils.startup import WindowsStartup, startup_command


class ClipVaultApplication(QObject):
    def __init__(
        self,
        application: QApplication,
        directory: Path,
        *,
        background=False,
        no_tray=False,
        enable_hotkey=True,
    ):
        super().__init__()
        self.application = application
        self.directory = directory
        self.store = SettingsStore(directory / "settings.json")
        settings_warning = None
        try:
            self.settings = self.store.load()
        except SettingsError:
            self.settings = Settings()
            settings_warning = "设置无法读取，已使用默认设置。原设置文件未删除。"
        self.application.setQuitOnLastWindowClosed(False)
        if sys.platform != "win32":
            self.application.setStyle("Fusion")
        apply_theme(application, self.settings.theme, self.settings.font_size)
        self.window = MainWindow(self.settings)
        self.window.setWindowIcon(QIcon(str(resource_path("clipvault.svg"))))
        self.mini = MiniWindow(self.window.model)
        self.mini.setWindowIcon(self.window.windowIcon())
        self.mini.apply_settings(self.settings)
        self.database = DatabaseService(directory / "history.sqlite3", self.settings, self)
        self.browser_bridge = BrowserBridge(self)
        self._browser_token = None
        self._browser_jobs = {}
        self._browser_list_job = None
        self._browser_preview_job = None
        self.clipboard = ClipboardMonitor(
            QtClipboardBackend(application.clipboard()), application.clipboard(), self
        )
        self.hotkeys = HotkeyManager(application, enabled=enable_hotkey)
        self.startup = WindowsStartup()
        self._search_job: tuple[int, int] | None = None
        self._preview_job: int | None = None
        self._actions: dict[int, str] = {}
        self._stats_job = None
        self._emoji_text = ""
        self._pending_reuse: list[tuple[int, str]] = []
        self._batch_message = ""
        self._manual_dialog: ManualEntryDialog | None = None
        self._manual_job: int | None = None
        self._manual_copy = False
        self._password_job = None
        self._stopping = False
        self.tray: QSystemTrayIcon | None = None
        self.refresh_timer = QTimer(self)
        self.refresh_timer.setSingleShot(True)
        self.refresh_timer.setInterval(100)
        self.refresh_timer.timeout.connect(self.window.refresh)
        self.browser_refresh_timer = QTimer(self)
        self.browser_refresh_timer.setSingleShot(True)
        self.browser_refresh_timer.setInterval(400)
        self.browser_refresh_timer.timeout.connect(self._query_browser_drafts)
        self.cleanup_timer = QTimer(self)
        self.cleanup_timer.setInterval(60 * 60 * 1000)
        self.cleanup_timer.timeout.connect(lambda: self.database.submit("cleanup"))
        self.cleanup_timer.start()
        self._connect()
        if self.settings.browser_sync_enabled:
            try:
                self._browser_token = pairing_token(self.directory)
                self.browser_bridge.start(self._browser_token)
                self.window.drafts_page.set_bridge_status(True)
            except (OSError, ValueError):
                self.window.drafts_page.set_bridge_status(
                    False, tr("Could not start browser sync. Check whether port 47963 is in use.")
                )
        if not no_tray and QSystemTrayIcon.isSystemTrayAvailable():
            self._create_tray()
        self.window.tray_available = self.tray is not None
        self.clipboard.set_paused(self.settings.paused)
        self.clipboard.clean_copied_text = self.settings.clean_copied_text
        if enable_hotkey:
            try:
                self.hotkeys.register(self.settings.hotkey)
            except (HotkeyError, ValueError):
                settings_warning = "全局快捷键注册失败，可能被其他应用占用。请在设置中更换组合。"
        self._hotkey_status()
        startup_warning = self._startup_status()
        if startup_warning and not settings_warning:
            settings_warning = startup_warning
        self.database.submit("initialize")
        if background and not no_tray and self.tray is None and sys.platform == "win32":
            # Explorer may still be initializing after sign-in.
            self._wait_for_tray(10)
        elif not background or self.tray is None:
            self.window.show()
            self.window.search.setFocus()
        if settings_warning:
            self.window.notify(settings_warning, persistent=True)
        elif sys.platform != "win32":
            self.window.notify("当前为非 Windows 环境；全局快捷键和开机启动仅在 Windows 提供。")

    def _wait_for_tray(self, attempts):
        if self._stopping or self.tray is not None:
            return
        if QSystemTrayIcon.isSystemTrayAvailable():
            self._create_tray()
            self.window.tray_available = True
        elif attempts:
            QTimer.singleShot(1000, self, lambda: self._wait_for_tray(attempts - 1))
        elif not self.mini.isVisible():
            self.window.show()

    def _connect(self):
        self.window.search_requested.connect(self._search)
        self.window.flag_requested.connect(
            lambda clip_id, key, value: self.database.submit("flag", (clip_id, key, value))
        )
        self.window.selected.connect(self._preview)
        self.window.copy_requested.connect(self._copy_id)
        self.window.manual_requested.connect(self._show_manual_entry)
        self.window.edit_requested.connect(self._edit_clip_id)
        self.window.batch_copy_requested.connect(self._copy_batch)
        self.window.panel_hidden.connect(self._schedule_reuse_flush)
        self.window.pause_requested.connect(self.toggle_pause)
        self.window.quit_requested.connect(self.quit)
        self.window.mini_requested.connect(self.show_mini)
        self.mini.copy_requested.connect(self._copy_id)
        self.mini.manual_requested.connect(self._show_manual_entry)
        self.mini.batch_copy_requested.connect(self._copy_batch)
        self.mini.panel_hidden.connect(self._schedule_reuse_flush)
        self.mini.markdown_copy_requested.connect(self._copy_markdown)
        self.mini.account_requested.connect(self._open_account)
        self.mini.full_requested.connect(self._show_full)
        self.mini.refresh_requested.connect(self.window.refresh)
        self.mini.more_requested.connect(self.window._load_more)
        self.mini.dismissed.connect(self._mini_dismissed)
        self.mini.preferences_requested.connect(self._mini_preferences)
        self.mini.geometry_changed.connect(self._mini_geometry)
        self.hotkeys.activated.connect(self.toggle_window)
        self.clipboard.captured.connect(
            lambda text, timestamp: self.database.submit("capture", (text, timestamp))
        )
        self.clipboard.rich_captured.connect(
            lambda rich, timestamp: self.database.submit("capture_rich", (rich, timestamp))
        )
        self.clipboard.status_changed.connect(self.window.listener_status)
        self.clipboard.skipped.connect(self._clipboard_skipped)
        self.clipboard.copied.connect(self._copied)
        self.clipboard.copied_batch.connect(self._copied_batch)
        self.database.result.connect(self._result)
        self.database.error.connect(self._error)
        self.browser_bridge.received.connect(
            self._receive_browser_draft, Qt.ConnectionType.QueuedConnection
        )
        drafts = self.window.drafts_page
        drafts.refresh_requested.connect(self._query_browser_drafts)
        drafts.selected.connect(self._preview_browser_draft)
        drafts.copy_requested.connect(self._copy_browser_draft)
        drafts.delete_requested.connect(
            lambda draft_id: self.database.submit("browser_draft_delete", draft_id)
        )
        drafts.clear_requested.connect(self._clear_browser_drafts)
        drafts.toggle_requested.connect(self._toggle_browser_sync)
        drafts.pairing_requested.connect(self._copy_browser_pairing)
        drafts.help_requested.connect(self._browser_help)
        preview = self.window.preview
        preview.copy_requested.connect(lambda: self._copy_id(self.window.current_id()))
        preview.email_copy_requested.connect(self._copy_email)
        preview.password_copy_requested.connect(self._copy_password)
        preview.edit_requested.connect(self._edit_selected)
        preview.password_edit_requested.connect(lambda: self._edit_selected(password=True))
        preview.favorite_requested.connect(lambda: self._flag("is_favorite"))
        preview.pin_requested.connect(lambda: self._flag("is_pinned"))
        preview.delete_requested.connect(self._delete)
        preview.format_requested.connect(self._format)
        preview.open_url_requested.connect(self._open_url)
        preview.language_requested.connect(
            lambda kind: self.database.submit("set_type", (self.window.current_id(), kind))
        )
        preview.markdown_copy_requested.connect(
            lambda mode: self._copy_markdown(self.window.current_id(), mode)
        )
        preview.markdown_requested.connect(
            lambda: self.database.submit("mark_markdown", self.window.current_id())
        )
        page = self.window.settings_page
        page.save_requested.connect(self.save_settings)
        page.startup_settings.clicked.connect(self._open_startup_settings)
        self.application.applicationStateChanged.connect(self._refresh_startup_status)
        page.clear_requested.connect(self.clear_history)
        page.open_data_requested.connect(self.open_data_folder)
        self.window.statistics_page.refresh_requested.connect(self._query_stats)
        self.window.statistics_page.reset_requested.connect(self._reset_stats)
        self.window.emoji_page.copy_requested.connect(self._copy_emoji)
        self.application.aboutToQuit.connect(self.shutdown)

    def _create_tray(self):
        self.tray = QSystemTrayIcon(self.window.windowIcon(), self)
        self.tray.setToolTip("ClipVault")
        menu = QMenu()
        show = QAction("打开 ClipVault", menu)
        show.triggered.connect(self._show_full)
        menu.addAction(show)
        self.tray_pause = QAction("暂停记录", menu)
        self.tray_pause.setCheckable(True)
        self.tray_pause.setChecked(self.settings.paused)
        self.tray_pause.triggered.connect(self.toggle_pause)
        menu.addAction(self.tray_pause)
        settings = QAction("设置", menu)
        settings.triggered.connect(self.show_settings)
        menu.addAction(settings)
        mini_action = QAction("Mini window", menu)
        mini_action.triggered.connect(self.show_mini)
        menu.addAction(mini_action)
        menu.addSeparator()
        quit_action = QAction("退出", menu)
        quit_action.triggered.connect(self.quit)
        menu.addAction(quit_action)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._tray_activated)
        self.tray.show()
        self.tray_menu = menu
        translate_widgets(menu)

    def _tray_activated(self, reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self._show_full()

    def _hotkey_status(self):
        if not self.hotkeys.available:
            self.window.hotkey_label.setText(tr("{key}  ·  Windows only", key=self.settings.hotkey))
        elif self.hotkeys.identifier is None:
            self.window.hotkey_label.setText(tr("Shortcut unavailable · change in Settings"))
        else:
            self.window.hotkey_label.setText(tr("{key}  to toggle", key=self.settings.hotkey))

    def toggle_window(self):
        if self._manual_dialog is not None:
            self._show_manual_entry()
            return
        if self.settings.shortcut_panel == "compact":
            if self.mini.isVisible() and self.mini.isActiveWindow():
                self.mini.hide()
            else:
                self.show_mini()
            return
        self.mini.hide()
        if (
            self.window.isVisible()
            and not self.window.isMinimized()
            and self.window.isActiveWindow()
        ):
            self.window.hide()
        else:
            self.window.show_panel(quick=True)

    def show_mini(self):
        self.window.hide()
        if self.window.scope not in CLIP_SCOPES:
            self.window.navigate(self.window._last_clip_scope)
        self.mini.show_panel()

    def _show_full(self):
        self.mini.hide()
        self.window.show_panel()

    def _mini_dismissed(self):
        if self.tray is None:
            self.window.showMinimized()

    def _mini_preferences(self, values):
        allowed = {"mini_opacity", "mini_topmost", "mini_glass"}
        if not isinstance(values, dict) or set(values) - allowed:
            return
        candidate = replace(self.settings, **values)
        try:
            self.store.save(candidate)
        except SettingsError:
            self.window.notify(tr("Mini window preferences could not be saved."), persistent=True)
            self.mini.apply_settings(self.settings)
            return
        self.settings = candidate
        self.clipboard.clean_copied_text = candidate.clean_copied_text
        self.window.settings = candidate
        page = self.window.settings_page
        page.current = replace(page.current, **values)
        page.mini_opacity.setValue(candidate.mini_opacity)
        page.mini_topmost.setChecked(candidate.mini_topmost)
        page.mini_glass.setChecked(candidate.mini_glass)
        self.mini.apply_settings(candidate)

    def _mini_geometry(self, geometry):
        if self._stopping:
            return
        candidate = replace(self.settings, mini_geometry=tuple(geometry))
        if candidate.mini_geometry == self.settings.mini_geometry:
            return
        try:
            self.store.save(candidate)
        except SettingsError:
            return
        self.settings = candidate
        self.clipboard.clean_copied_text = candidate.clean_copied_text
        self.window.settings = candidate
        self.window.settings_page.current = replace(
            self.window.settings_page.current, mini_geometry=tuple(geometry)
        )

    def show_settings(self):
        self.mini.hide()
        self.window.show_panel()
        self.window.navigate("settings")

    def _search(self, request):
        self._search_job = (self.database.submit("search", request), request.offset)

    def _preview(self, clip_id):
        self._password_job = None
        self._preview_job = self.database.submit("preview", clip_id)

    def _receive_browser_draft(self, draft, acknowledgement):
        if self._stopping:
            acknowledgement["event"].set()
            return
        job = self.database.submit("browser_draft_save", draft)
        self._browser_jobs[job] = acknowledgement

    def _toggle_browser_sync(self, enabled):
        candidate = replace(self.settings, browser_sync_enabled=enabled)
        try:
            if enabled:
                self._browser_token = pairing_token(self.directory)
                self.browser_bridge.start(self._browser_token)
            self.store.save(candidate)
        except (OSError, ValueError, SettingsError):
            if enabled:
                self.browser_bridge.stop()
            self.window.drafts_page.set_bridge_status(
                self.browser_bridge.server is not None,
                tr("Could not start browser sync. Check whether port 47963 is in use.")
                if enabled
                else tr("Could not save browser sync settings."),
            )
            return
        if not enabled:
            self.browser_bridge.stop()
        self.settings = candidate
        self.window.settings = candidate
        self.window.settings_page.current = replace(
            self.window.settings_page.current, browser_sync_enabled=enabled
        )
        self.database.submit("configure", candidate)
        self.window.drafts_page.set_bridge_status(enabled)

    def _copy_browser_pairing(self):
        if self.browser_bridge.server is None or not self._browser_token:
            return
        try:
            self.clipboard.backend.write_text(self._browser_token)
        except (ClipboardUnavailable, RuntimeError, OSError):
            self.window.notify(tr("Could not copy the pairing code. Please retry."))
            return
        self.window.notify(tr("Pairing code copied. Paste it into the browser extension."))

    def _browser_help(self):
        QDesktopServices.openUrl(
            QUrl("https://github.com/fqxxzyw/ClipVault/blob/main/docs/BROWSER_DRAFTS.md")
        )

    def _query_browser_drafts(self):
        self._browser_list_job = self.database.submit(
            "browser_draft_list", self.window.drafts_page.search.text()
        )

    def _preview_browser_draft(self, draft_id):
        self._browser_preview_job = self.database.submit("browser_draft_get", draft_id)

    def _copy_browser_draft(self, text):
        self._emoji_text = ""
        self.clipboard.copy(text, 0, clean=False)

    def _clear_browser_drafts(self):
        if (
            QMessageBox.question(
                self.window,
                tr("Clear drafts…"),
                tr("Clear browser drafts? Browser-local copies will remain."),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            == QMessageBox.StandardButton.Yes
        ):
            self.database.submit("browser_draft_clear")

    def _copy_id(self, clip_id):
        if clip_id is not None:
            self._actions[self.database.submit("get", clip_id)] = "copy"

    def _edit_clip_id(self, clip_id):
        self._actions[self.database.submit("get", clip_id)] = "edit"

    def _open_account(self, clip_id):
        self.window._selected_id = clip_id
        self._show_full()

    def _copy_email(self):
        clip = self.window.preview.clip
        if clip and clip.id == self.window.current_id() and clip.content_type == "email":
            address = email_address(clip.content)
            if address:
                self.clipboard.copy(address, clip.id, clean=False)

    def _copy_password(self):
        clip = self.window.preview.clip
        if clip and clip.id == self.window.current_id() and clip.has_password:
            self._password_job = self.database.submit("protected_password", clip.id)

    def _password_ready(self, protected):
        self._password_job = None
        clip = self.window.preview.clip
        if (
            self._stopping
            or not self.window.preview.isVisible()
            or not clip
            or not clip.has_password
            or clip.id != self.window.current_id()
        ):
            return
        try:
            self.clipboard.copy_password(
                passwords.unprotect(protected, email_address(clip.content))
            )
        except passwords.PasswordError:
            self.window.notify(tr("Could not unlock this password. Check your Windows account."))
        except (ClipboardUnavailable, RuntimeError, OSError):
            self._clipboard_skipped("copy_failed")
        else:
            self.window.action_feedback(
                tr("Password copied. Clears in 30 seconds unless replaced.")
            )
            if self.window.quick_mode:
                self.window.hide()

    def _edit_selected(self, *, password=False):
        clip = self.window.preview.clip
        if (
            clip
            and clip.id == self.window.current_id()
            and clip.content_type not in {"image", "files"}
        ):
            self._show_manual_entry(clip, password=password)

    def _show_manual_entry(self, clip=None, *, password=False):
        self._password_job = None
        if self.mini.isVisible():
            self._show_full()
        if self._manual_dialog is not None:
            self._manual_dialog.raise_()
            self._manual_dialog.activateWindow()
            return
        dialog = ManualEntryDialog(
            self.window, clip, email_mode=not clip and self.window.scope == "email"
        )
        self._manual_dialog = dialog
        dialog.password_focus.connect(self._password_focus)
        dialog.save_requested.connect(self._save_manual)
        dialog.finished.connect(self._manual_finished)
        dialog.open()
        if password:
            dialog.password.setFocus()

    def _password_focus(self, focused):
        self.clipboard.password_input_active = focused

    def _manual_finished(self, _result):
        dialog, self._manual_dialog = self._manual_dialog, None
        self._password_focus(False)
        if dialog is not None:
            dialog.password.clear()
            dialog.deleteLater()

    def _save_manual(self, entry, copy_after):
        if self._manual_job is None:
            self._manual_copy = copy_after
            self._manual_job = self.database.submit("manual_save", entry)

    def _copy_batch(self, clip_ids):
        if clip_ids:
            self.database.submit("get_batch", list(clip_ids))

    def _queue_reuse(self, ids):
        ids = list(ids)
        self.database.submit("record_reuse", len(ids))
        copied_at = datetime.now(UTC)
        for index, clip_id in enumerate(ids):
            self._pending_reuse = [item for item in self._pending_reuse if item[0] != clip_id]
            timestamp = (copied_at + timedelta(microseconds=index)).isoformat(
                timespec="microseconds"
            )
            self._pending_reuse.append((clip_id, timestamp))
        self._schedule_reuse_flush()

    def _schedule_reuse_flush(self):
        QTimer.singleShot(0, self._flush_pending_reuse)

    def _flush_pending_reuse(self, *, force=False):
        if not self._pending_reuse:
            return
        if not force and (
            (self.window.isVisible() and not self.window.isMinimized())
            or (self.mini.isVisible() and not self.mini.isMinimized())
        ):
            return
        ids, self._pending_reuse = self._pending_reuse, []
        self.database.submit("touch_many", ids)

    def _copy_markdown(self, clip_id, mode):
        if clip_id is not None:
            if mode == "plain":
                self.database.submit("markdown_plain", clip_id)
            elif mode == "markdown":
                self._copy_id(clip_id)

    def _copy_emoji(self, text):
        self._emoji_text = text
        self.clipboard.copy(text, 0)

    def _query_stats(self):
        days = self.window.statistics_page.period.currentData()
        end = datetime.now().date() + timedelta(days=1)
        bounds = ((end - timedelta(days=days)).isoformat(), end.isoformat()) if days else ("", "")
        self._stats_job = self.database.submit("stats", bounds)

    def _reset_stats(self):
        if (
            QMessageBox.question(
                self.window,
                tr("Reset statistics"),
                tr("Delete all aggregate counters? Clipboard history will be kept."),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            == QMessageBox.StandardButton.Yes
        ):
            self.database.submit("reset_stats")

    def _flag(self, flag):
        clip = self.window.preview.clip
        if clip is not None and clip.id == self.window.current_id():
            self.database.submit("flag", (clip.id, flag, not getattr(clip, flag)))

    def _delete(self):
        clip = self.window.preview.clip
        if not clip or clip.id != self.window.current_id():
            return
        if clip.has_password:
            question = QMessageBox(self.window)
            question.setWindowFlag(Qt.WindowType.FramelessWindowHint)
            question.setIcon(QMessageBox.Icon.Warning)
            question.setText(tr("Delete this email and its saved password?"))
            question.setInformativeText(tr("This cannot be undone."))
            question.setStandardButtons(
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            question.setDefaultButton(QMessageBox.StandardButton.No)
            answer = question.exec()
            question.deleteLater()
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.database.submit("delete", clip.id)

    def _format(self):
        clip = self.window.preview.clip
        if clip and clip.content_type == "json":
            self.database.submit("format", clip.id)

    def _open_url(self):
        clip = self.window.preview.clip
        if clip and clip.content_type == "url" and is_web_url(clip.content.strip()):
            if not QDesktopServices.openUrl(QUrl(clip.content.strip())):
                self.window.notify("无法打开默认浏览器。")

    def _copied(self, clip_id):
        if clip_id:
            self._queue_reuse([clip_id])
        elif not self.settings.paused and self._emoji_text:
            from clipvault.database.models import utc_now

            self.database.submit("capture", (self._emoji_text, utc_now()))
        self.window.action_feedback(tr("已复制到系统剪贴板。"))
        self.mini.show_copied()
        if self.mini.isVisible() and not self.settings.mini_topmost:
            self.mini.dismiss_panel()
        if self.settings.copy_notification and self.tray is not None:
            self.tray.showMessage(
                "ClipVault", tr("已复制到剪贴板"), QSystemTrayIcon.MessageIcon.Information, 1400
            )
        if self.window.quick_mode:
            self.window.hide()

    def _copied_batch(self, clip_ids):
        # Touch in reverse display order so the selected items retain their relative order.
        self._queue_reuse(reversed(clip_ids))
        self.window.notify(self._batch_message or tr("Selected clips copied."))
        self.mini.show_copied()
        if self.mini.isVisible() and not self.settings.mini_topmost:
            self.mini.dismiss_panel()
        if self.window.quick_mode:
            self.window.hide()

    def _clipboard_skipped(self, reason):
        messages = {
            "too_long": tr("Image or file selection exceeds the capture limit."),
            "copy_failed": "系统剪贴板暂时不可写，请重试复制。",
        }
        if reason in messages:
            self.window.notify(messages[reason])

    def _result(self, job_id, name, value):
        if name == "browser_draft_save":
            acknowledgement = self._browser_jobs.pop(job_id, None)
            if acknowledgement is not None:
                acknowledgement["ok"] = True
                acknowledgement["event"].set()
            if self.window.scope == "drafts":
                self.browser_refresh_timer.start()
        elif name == "browser_draft_list" and job_id == self._browser_list_job:
            self.window.drafts_page.set_drafts(value)
        elif name == "browser_draft_get" and job_id == self._browser_preview_job:
            if value is None or value["draft_id"] == self.window.drafts_page.current_id():
                self.window.drafts_page.set_preview(value)
        elif name in {"browser_draft_delete", "browser_draft_clear"}:
            self._query_browser_drafts()
        elif name == "search":
            if self._search_job is not None and self._search_job[0] == job_id:
                current = self.mini.list_view.currentIndex()
                selected = current.data(Qt.ItemDataRole.UserRole).id if current.isValid() else None
                self.window.accept_page(value, append=self._search_job[1] != 0)
                if self.mini.isVisible() and self.window.model.items:
                    row = next(
                        (
                            i
                            for i, item in enumerate(self.window.model.items)
                            if item.id == selected
                        ),
                        0,
                    )
                    index = self.window.model.index(row, 0)
                    if self.mini.list_view.batch_mode:
                        self.mini.list_view.selectionModel().setCurrentIndex(
                            index, QItemSelectionModel.SelectionFlag.NoUpdate
                        )
                    else:
                        self.mini.list_view.setCurrentIndex(index)
        elif name == "preview":
            if job_id == self._preview_job:
                clip, rendered, image = value
                if clip is None or clip.id == self.window.current_id():
                    preview = self.window.preview
                    self.window.motion.transition(
                        preview, lambda: preview.set_clip(clip, rendered, image)
                    )
        elif name == "get":
            action = self._actions.pop(job_id, None)
            if action == "edit" and value is not None and value.id == self.window.current_id():
                self._show_manual_entry(value)
            elif action == "copy" and value is not None:
                if value.content_type == "image":
                    self.database.submit("get_image", value.id)
                else:
                    self.clipboard.copy(
                        value.content, value.id, clean=value.content_type != "files"
                    )
        elif name == "get_image" and value is not None:
            clip_id, image = value
            if not image.isNull():
                self.clipboard.copy_image(image, clip_id)
        elif name == "protected_password" and job_id == self._password_job:
            self._password_ready(value)
        elif name == "manual_save" and job_id == self._manual_job:
            copy_after = self._manual_copy
            self._manual_job = None
            if self._manual_dialog is not None:
                self._manual_dialog.set_busy(False)
                self._manual_dialog.accept()
            self.refresh_timer.stop()
            self.window.reveal_saved(value["clip_id"], value["kind"], value["favorite"])
            self.window.action_feedback(
                tr("Saved to Favorites." if value["favorite"] else "Saved to history.")
            )
            if copy_after:
                self._copy_id(value["clip_id"])
        elif name == "get_batch":
            try:
                batch = prepare_batch(
                    value, self.directory / "clipboard-cache", clean=self.settings.clean_copied_text
                )
            except (OSError, ValueError):
                self.window.notify(tr("Could not prepare the selected clips. Please try again."))
                return
            if batch.images and batch.text:
                self._batch_message = tr("Copied. Paste into a rich-text app to include images.")
            elif len(batch.images) > 1:
                self._batch_message = tr("Copied images. Paste as files or into a rich-text app.")
            else:
                self._batch_message = tr("Selected clips copied.")
            self.clipboard.copy_batch(batch)
        elif name in {"format", "markdown_plain"} and value is not None:
            clip_id, text = value
            self.clipboard.copy(text, clip_id)
            # Formatting is explicitly copied, but does not overwrite or add a history entry.
        elif name in {"capture", "capture_rich"}:
            if value["clip_id"] is not None:
                self.refresh_timer.start()
            elif value["reason"] == "sensitive":
                self.window.notify("隐私过滤：疑似敏感内容未记录。")
            elif value["reason"] in {"too_long", "invalid_text"}:
                self.window.notify("内容过长或包含无效字符，未记录。")
            elif value["reason"] == "image_too_large":
                self.window.notify(tr("Image exceeds the 8 MiB storage limit and was not saved."))
        elif name == "stats" and job_id == self._stats_job:
            self.window.statistics_page.update_values(value)
        elif name == "record_reuse" and self.window.scope == "stats":
            self._query_stats()
        elif name == "reset_stats":
            self._query_stats()
        elif name in {
            "initialize",
            "flag",
            "delete",
            "touch",
            "touch_many",
            "clear",
            "cleanup",
            "mark_markdown",
            "set_type",
        }:
            self.refresh_timer.start()
            if name == "delete" and value:
                self.window.notify(tr("Clip deleted."))
            if name == "clear":
                self.window.notify(
                    tr(
                        "Cleared {count:,} ordinary clips. Favorites and pins were kept.",
                        count=value,
                    )
                )

    def _error(self, job_id, name, message):
        self._actions.pop(job_id, None)
        if name == "protected_password" and job_id == self._password_job:
            self._password_job = None
        if name == "browser_draft_save":
            acknowledgement = self._browser_jobs.pop(job_id, None)
            if acknowledgement is not None:
                acknowledgement["event"].set()
            self.window.notify(
                tr("Browser draft sync could not save. The extension keeps its local copy."),
                persistent=True,
            )
            return
        if name == "manual_save" and job_id == self._manual_job:
            self._manual_job = None
            if self._manual_dialog is not None:
                self._manual_dialog.set_busy(False)
                self._manual_dialog.show_error(
                    tr("This body already exists. Edit the existing clip to avoid overwriting it.")
                    if message == "duplicate_clip"
                    else tr("Could not save. Your text is still here; check storage and try again.")
                )
                return
        if name == "preview" and job_id == self._preview_job:
            self.window.preview.set_clip(None, "")
        if name == "search" and self._search_job and job_id == self._search_job[0]:
            self.window.search_busy = False
            self.window.load_more.setEnabled(True)
        if name == "get_batch":
            message = tr(
                "Could not copy selection. Check it still exists and images total at most 40 MiB."
            )
        self.window.notify(message, persistent=True)
        self.window.listener_label.setText(tr("●  Storage error · retry available"))

    def toggle_pause(self):
        settings = replace(self.settings, paused=not self.settings.paused)
        try:
            self.store.save(settings)
        except SettingsError:
            self.window.notify("暂停状态无法保存。请检查数据目录权限。", persistent=True)
            if self.tray is not None:
                self.tray_pause.setChecked(self.settings.paused)
            return
        self.settings = settings
        self.clipboard.set_paused(settings.paused)
        self.clipboard.clean_copied_text = settings.clean_copied_text
        self.database.submit("configure", settings)
        self.window.apply_settings(settings)
        if self.tray is not None:
            self.tray_pause.setChecked(settings.paused)
        self.window.notify(
            "已暂停记录。" if settings.paused else "已恢复记录；暂停期间的内容不会补录。"
        )

    def _refresh_startup_status(self, state):
        if not self._stopping and state == Qt.ApplicationState.ApplicationActive:
            self._startup_status()

    def _open_startup_settings(self):
        if not QDesktopServices.openUrl(QUrl("ms-settings:startupapps")):
            self.window.notify(tr("Open Windows Settings → Apps → Startup."))

    def _startup_status(self):
        page = self.window.settings_page
        warning = ""
        if self.startup.available and self.settings.start_at_login:
            try:
                if self.startup.snapshot().value != startup_command():
                    warning = tr("Startup path changed. Save settings to register this copy.")
                elif self.startup.disabled_by_windows():
                    warning = tr("Windows disabled ClipVault. Enable it in Startup apps.")
            except OSError:
                warning = tr("Could not read Windows startup settings.")
        page.startup_status.setText(warning)
        page.startup_status.setVisible(bool(warning))
        return warning

    def save_settings(self, candidate: Settings):
        old = self.settings
        candidate = replace(candidate, paused=old.paused, mini_geometry=old.mini_geometry)
        startup_snapshot = None
        changed_hotkey = False
        try:
            candidate.validate()
            candidate = replace(candidate, hotkey=parse_hotkey(candidate.hotkey).display)
            self.hotkeys.register(candidate.hotkey)
            changed_hotkey = candidate.hotkey != old.hotkey
            # A portable upgrade can move the executable without changing the preference.
            if self.startup.available and (candidate.start_at_login or old.start_at_login):
                previous = self.startup.snapshot()
                expected = startup_command() if candidate.start_at_login else None
                if previous.value != expected:
                    startup_snapshot = previous
                    self.startup.set_enabled(candidate.start_at_login)
            self.store.save(candidate)
        except (SettingsError, ValueError, HotkeyError, OSError) as error:
            rollback_failed = False
            try:
                if startup_snapshot is not None:
                    self.startup.restore(startup_snapshot)
                if changed_hotkey:
                    self.hotkeys.register(old.hotkey)
            except (HotkeyError, OSError):
                rollback_failed = True
            if isinstance(error, HotkeyError):
                message = tr("快捷键注册失败，可能与其他软件冲突；原快捷键仍然有效。")
            elif isinstance(error, (SettingsError, ValueError)):
                message = tr("设置无效或无法保存。请检查快捷键格式和数据目录权限。")
            else:
                message = tr("无法更新 Windows 开机启动项，请检查当前用户权限。")
            if rollback_failed:
                message += tr(" 部分系统设置无法恢复，请重新保存设置。")
            self.window.notify(message, persistent=True)
            self._hotkey_status()
            return
        self.settings = candidate
        self.clipboard.clean_copied_text = candidate.clean_copied_text
        self.database.submit("configure", candidate)
        self.database.submit("cleanup")
        apply_theme(self.application, candidate.theme, candidate.font_size)
        self.window.apply_settings(candidate)
        self.mini.apply_settings(candidate)
        if self.tray is not None:
            translate_widgets(self.tray_menu)
        self._hotkey_status()
        current = self.window.current_id()
        if current is not None:
            self._preview(current)
        warning = self._startup_status()
        self.window.notify(warning or "设置已保存并立即生效。", persistent=bool(warning))

    def clear_history(self):
        answer = QMessageBox.question(
            self.window,
            tr("清空普通历史记录"),
            tr("Clear ordinary clips? Favorites, pins and saved passwords will be kept."),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.database.submit("clear")

    def open_data_folder(self):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.directory))):
            self.window.notify("无法打开本地数据目录。")

    def quit(self):
        self.shutdown()
        self.application.quit()

    def shutdown(self):
        if self._stopping:
            return
        self._stopping = True
        self.application.applicationStateChanged.disconnect(self._refresh_startup_status)
        self._flush_pending_reuse(force=True)
        self.refresh_timer.stop()
        self.browser_refresh_timer.stop()
        self.cleanup_timer.stop()
        self.browser_bridge.stop()
        self.clipboard.close()
        self.hotkeys.close()
        if self.tray is not None:
            self.tray.hide()
        self.database.close()
        self.window.motion.stop()
        self.mini.geometry_timer.stop()
        self.mini.glow_animation.stop()
        self.mini.hide()
        self.window.hide()
