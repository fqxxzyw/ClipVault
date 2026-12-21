"""Desktop integration checks, without touching the user's actual startup entry."""

from dataclasses import replace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QSystemTrayIcon

from clipvault.ui.i18n import tr
from clipvault.ui.icons import icon
from clipvault.utils.settings import SettingsError
from clipvault.utils.startup import StartupState, WindowsStartup, startup_command


class MemoryStartup(WindowsStartup):
    available = True

    def __init__(self, value):
        self.saved = StartupState(value)
        self.writes = []
        self.disabled = False

    def snapshot(self):
        return self.saved

    def restore(self, state):
        self.writes.append(state)
        self.saved = state

    def disabled_by_windows(self):
        return self.disabled


@pytest.mark.parametrize("old", [None, "missing.exe --background"])
def test_portable_upgrade_repairs_changed_path_on_save(app, old):
    app.startup = MemoryStartup(old)
    app.settings = replace(app.settings, start_at_login=True)
    assert app._startup_status()
    assert app.startup.writes == []
    app.save_settings(app.settings)
    assert app.startup.saved == StartupState(startup_command())
    assert not app._startup_status()
    app.save_settings(app.settings)
    assert len(app.startup.writes) == 1
    app.save_settings(replace(app.settings, start_at_login=False))
    assert app.startup.saved.value is None


def test_system_disabled_does_not_bypass_windows(app):
    app.startup = MemoryStartup(startup_command())
    app.startup.disabled = True
    app.save_settings(replace(app.settings, start_at_login=True))
    assert app.startup.writes == []
    assert app.window.settings_page.startup_status.text() == tr(
        "Windows disabled ClipVault. Enable it in Startup apps."
    )
    app.startup.disabled = False
    app._refresh_startup_status(Qt.ApplicationState.ApplicationActive)
    assert app.window.settings_page.startup_status.isHidden()


def test_failed_settings_save_restores_old_startup(app, monkeypatch):
    app.startup = MemoryStartup("previous.exe --background")

    def fail(_):
        raise SettingsError("simulated write failure")

    monkeypatch.setattr(app.store, "save", fail)
    app.save_settings(replace(app.settings, start_at_login=True))
    assert app.startup.saved.value == "previous.exe --background"
    assert not app.settings.start_at_login


def test_registration_verifies_write(monkeypatch):
    startup = MemoryStartup(None)
    monkeypatch.setattr(startup, "restore", lambda state: None)
    with pytest.raises(OSError):
        startup.set_enabled(True)


def test_background_waits_for_explorer(app, monkeypatch, qtbot):
    app.window.hide()
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", lambda: False)
    app._wait_for_tray(1)
    assert app.tray is None and not app.window.isVisible()
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", lambda: True)
    qtbot.waitUntil(lambda: app.window.tray_available, timeout=2200)
    assert app.tray is not None and not app.window.isVisible()


def test_clear_filters_once_and_emoji_search(app, qtbot):
    w = app.window
    w.search.setText("query")
    w.type_filter.setCurrentIndex(1)
    w.date_filter.setCurrentIndex(w.date_filter.findData(-1))
    with qtbot.waitSignal(w.search_requested) as signal:
        w.clear_filter.click()
    request = signal.args[0]
    assert request.content_type == "all" and not request.date_from and not request.query
    assert w.date_range_widget.isHidden() and not w.debounce.isActive()
    w.navigate("emoji")
    w.emoji_page.search.setText("rocket")
    assert [btn._emoji for btn, _ in w.emoji_page.buttons if not btn.isHidden()] == ["🚀"]


def test_svg_scale_and_reduced_motion(app):
    pixmap = icon("clipboard").pixmap(48, 48)
    assert not pixmap.isNull() and pixmap.width() >= 48
    app.save_settings(replace(app.settings, reduce_motion=True))
    app.window.navigate("settings")
    toggle = app.window.settings_page.quit_on_close
    toggle.click()
    assert toggle.progress == float(toggle.isChecked())
    assert not app.window.motion.active


def test_single_title_row(app, qtbot):
    window = app.window
    if not window.custom_frame:
        pytest.skip("Native system frame")
    assert window.windowFlags() & Qt.WindowType.FramelessWindowHint
    assert len(window.caption_buttons) == 3
    window.caption_buttons[1].click()
    qtbot.waitUntil(window.isMaximized)
    window.caption_buttons[1].click()
    qtbot.waitUntil(lambda: not window.isMaximized())
