import sqlite3
import sys
from dataclasses import replace

import pytest
from PySide6.QtCore import QMimeData, Qt, QTimer
from PySide6.QtWidgets import QLineEdit, QMessageBox

from clipvault.core import passwords
from clipvault.core.batch import prepare_batch
from clipvault.core.classifier import classify, email_address
from clipvault.core.clipboard import (
    EXCLUDE_FORMAT,
    EXCLUDE_MIME,
    SECRET_MIME,
    ClipboardMonitor,
    QtClipboardBackend,
)
from clipvault.database.models import ManualEntry, SearchRequest, utc_now
from clipvault.database.repository import DuplicateClip, Repository
from clipvault.ui.i18n import tr
from clipvault.ui.windows_frame import frame_attributes

ADDRESS = "name.last+tag@research.example.org"


@pytest.mark.parametrize(
    "text", [ADDRESS, "  " + ADDRESS + "\n", f"邮箱：{ADDRESS}。", f"Contact <{ADDRESS}>"]
)
def test_detect_one_email(text):
    assert classify(text) == "email"
    assert email_address(text) == ADDRESS


@pytest.mark.parametrize(
    "text",
    [
        "host@example",
        "a@-example.com",
        "a@example-.com",
        "a..b@example.com",
        "@example.com",
        "user@@example.com",
        ".local@example.com",
        "a@b..com",
        "a@example.c",
        "one@example.org two@example.org",
        "https://example.org/path/user@example.net",
        "a" * 65 + "@example.com",
        '{"email": "someone@example.org"}',
        "def address():\n    return 'demo@example.org'",
        "# Recipient\n\nme@example.org",
    ],
)
def test_do_not_turn_ambiguous_content_into_an_account(text):
    assert classify(text) != "email"


@pytest.mark.parametrize("fts", [True, False])
def test_titles_can_be_found_across_fields_and_do_not_replace_content(repository, fts, tmp_path):
    repo = repository
    repo.fts_available = fts and repo.fts_available
    clip = repo.save_manual(ManualEntry("Body\n  line two", True, "Project 100%_中文"))
    assert repo.upsert(clip.content) == replace(clip, updated_at=repo.get(clip.id).updated_at)
    for query in ["oject", "PROJECT body", "100%_ 中", "中文 two"]:
        page = repo.search(SearchRequest(query=query))
        assert page.matching == 1 and page.items[0].title == clip.title
    assert repo.search(SearchRequest(query="100%_x")).matching == 0
    assert prepare_batch([(clip, None)], tmp_path).text == clip.content
    edited = repo.save_manual(ManualEntry("revised text", False, "another", clip.id))
    assert edited.id == clip.id and edited.created_at == clip.created_at
    assert not edited.is_favorite
    assert repo.search(SearchRequest(query="PROJECT")).matching == 0
    assert repo.search(SearchRequest(query="another revised")).matching == 1
    assert repo.upsert("revised text").id == clip.id
    assert repo.count() == 1


def test_v5_upgrade_rebuilds_title_index_and_finds_old_emails(tmp_path):
    db = tmp_path / "history.sqlite3"
    with sqlite3.connect(db) as conn:
        conn.executescript("""
        CREATE TABLE clipboard_history(
            id INTEGER PRIMARY KEY, content TEXT, content_hash TEXT UNIQUE, content_type TEXT,
            created_at TEXT, updated_at TEXT, is_favorite INTEGER, is_pinned INTEGER
        );
        CREATE TABLE browser_drafts(draft_id TEXT PRIMARY KEY, updated_at TEXT);
        INSERT INTO clipboard_history VALUES(1,'old@example.com','hash','text','a','b',1,1);
        INSERT INTO clipboard_history VALUES(2,'example note','other','text','a','b',0,0);
        PRAGMA user_version = 5;
        """)
        try:
            conn.execute(
                "CREATE VIRTUAL TABLE history_fts USING fts5(content, "
                "content='clipboard_history',content_rowid='id',tokenize='trigram')"
            )
        except sqlite3.OperationalError:
            pass
    conn.close()
    repo = Repository(db)
    try:
        clip = repo.get(1)
        assert clip.title == "" and clip.content_type == "email" and not clip.has_password
        assert clip.is_favorite and clip.is_pinned
        assert repo.search(SearchRequest(scope="email")).matching == 1
        assert repo.search(SearchRequest(content_type="email")).matching == 1
        repo.save_manual(ManualEntry(clip.content, True, "campus", clip.id))
        assert repo.search(SearchRequest(query="campus example")).matching == 1
        assert repo.search(SearchRequest(query="example")).matching == 2
    finally:
        repo.close()


def test_password_metadata_dedup_cleanup_and_delete(repository, tmp_path):
    repo = repository
    entry = ManualEntry(ADDRESS, False, "Research account", protected_password=b"opaque-value")
    clip = repo.save_manual(entry)
    assert clip.has_password and "opaque-value" not in repr(clip)
    assert repo.upsert(ADDRESS).has_password
    assert repo.search(SearchRequest(query="opaque")).matching == 0
    assert repo.search(SearchRequest()).items[0].has_password
    assert repo.save_manual(ManualEntry(ADDRESS, False, "renamed", clip.id)).has_password
    assert repo.protected_password(clip.id) == b"opaque-value"
    result = prepare_batch([(clip, None)], tmp_path)
    assert result.text == ADDRESS and "opaque" not in result.html
    repo.set_type(clip.id, "text")
    assert repo.get(clip.id).content_type == "email"
    repo.upsert("ordinary")
    repo.upsert("newer")
    assert repo.cleanup(0, 1) == 1
    assert repo.clear_ordinary() == 1
    assert repo.protected_password(clip.id)
    assert repo.delete(clip.id) == 1
    assert not repo.protected_password(clip.id)


def test_protected_clip_edit_and_atomic_failure(repository):
    repo = repository
    clip = repo.save_manual(ManualEntry(ADDRESS, True, "original", protected_password=b"one"))
    with pytest.raises(DuplicateClip):
        repo.save_manual(ManualEntry(ADDRESS, False, "overwrite", protected_password=b"two"))
    assert repo.get(clip.id) == clip
    assert repo.protected_password(clip.id) == b"one"
    other = repo.upsert("other")
    with pytest.raises(DuplicateClip):
        repo.save_manual(ManualEntry(ADDRESS, True, "edit", other.id))
    with pytest.raises(ValueError):
        repo.save_manual(ManualEntry("not an account", False, protected_password=b"bad"))
    with pytest.raises(ValueError):
        repo.save_manual(ManualEntry("other@example.com", True, "", clip.id))
    with pytest.raises(ValueError):
        repo.save_manual(ManualEntry(ADDRESS + "\n密码：plaintext", False))
    assert repo.count() == 2
    repo.save_manual(ManualEntry(ADDRESS, False, "", clip.id, b"replacement"))
    assert repo.protected_password(clip.id) == b"replacement"
    changed = repo.save_manual(
        ManualEntry("other@example.com", True, "", clip.id, remove_password=True)
    )
    assert changed.content_type == "email" and not changed.has_password
    assert not repo.protected_password(clip.id)


@pytest.mark.windows
@pytest.mark.skipif(sys.platform != "win32", reason="Windows DPAPI only")
def test_windows_current_user_protection_roundtrip():
    text = "  Windows 測試 🤍\u200b  "
    blob = passwords.protect(text, ADDRESS)
    assert text.encode() not in blob
    assert passwords.unprotect(blob, ADDRESS) == text
    with pytest.raises(passwords.PasswordError):
        passwords.unprotect(blob, "other@example.com")


def test_unavailable_provider_never_saves_plaintext(monkeypatch):
    monkeypatch.setattr(passwords, "available", lambda: False)
    with pytest.raises(passwords.PasswordError):
        passwords.protect("test", ADDRESS)
    with pytest.raises(passwords.PasswordError):
        passwords.unprotect(b"test", ADDRESS)


def test_protected_clipboard_does_not_capture_clean_or_erase_new_content(qapp, qtbot):
    clipboard = qapp.clipboard()
    backend = QtClipboardBackend(clipboard)
    monitor = ClipboardMonitor(backend, clipboard)
    monitor.clean_copied_text = True
    seen = []
    monitor.captured.connect(lambda text, _stamp: seen.append(text))
    monitor.copied.connect(lambda _: seen.append("regular copy"))
    try:
        monitor.copy_password("  untouched\u200b  ")
        assert clipboard.text() == "  untouched\u200b  "
        assert clipboard.mimeData().hasFormat(SECRET_MIME)
        assert clipboard.mimeData().hasFormat(EXCLUDE_FORMAT)
        assert monitor.password_timer.interval() == 30_000
        monitor.on_change()
        assert not seen
        old_token = monitor._secret_token
        monitor.copy_password("replacement")
        backend.clear_password(old_token)
        assert clipboard.text() == "replacement"
        monitor.password_timer.start(25)
        qtbot.waitUntil(lambda: not clipboard.text())
        assert not seen
        monitor.copy_password("synthetic")
        clipboard.setText("a later copy")
        monitor.clear_password()
        assert clipboard.text() == "a later copy"
        assert seen == ["a later copy"]
        for fmt in (EXCLUDE_FORMAT, EXCLUDE_MIME, SECRET_MIME):
            mime = QMimeData()
            mime.setData(fmt, b"1")
            mime.setText("excluded")
            clipboard.setMimeData(mime)
            assert backend.read_payload().internal
        assert seen == ["a later copy"]
        monitor.copy_password("on close")
        monitor.close()
        assert not clipboard.text()
    finally:
        monitor.close()
        clipboard.clear()


@pytest.fixture
def fake_dpapi(monkeypatch):
    # Test UI and storage on all CI platforms without a plaintext production fallback.
    store = {}

    def protect(value, address):
        key = f"opaque-{len(store)}".encode()
        store[(key, address)] = value
        return key

    monkeypatch.setattr(passwords, "available", lambda: True)
    monkeypatch.setattr(passwords, "protect", protect)
    monkeypatch.setattr(passwords, "unprotect", lambda key, address: store[(key, address)])
    return store


@pytest.mark.parametrize("language", ["zh_CN", "en"])
def test_small_editor_fits_password_and_warning_at_max_font(app, qtbot, fake_dpapi, language):
    app.save_settings(replace(app.settings, language=language, font_size=20))
    app.database.submit("capture", (ADDRESS, utc_now()))
    qtbot.waitUntil(lambda: app.window.preview.clip is not None)
    app._show_manual_entry(replace(app.window.preview.clip, has_password=True))
    d = app._manual_dialog
    d.resize(d.minimumSize())
    d.editor.setPlainText("other@example.com")
    qtbot.waitUntil(d.error.isVisible)
    d.layout().activate()
    assert d.editor.geometry().bottom() < d.account.y()
    assert d.password.geometry().bottom() < d.account.height()
    assert d.error.height() >= d.error.heightForWidth(d.error.width())
    assert d.error.geometry().bottom() < d.save_copy.y()
    assert d.save_copy.height() >= d.save_copy.minimumSizeHint().height()
    d.reject()


def test_editor_and_password_lifecycle(app, qtbot, qapp, fake_dpapi):
    w = app.window
    app.save_settings(
        replace(app.settings, language="zh_CN", clean_copied_text=True, reduce_motion=True)
    )
    w.navigate("email")
    qtbot.waitUntil(lambda: not w.search_busy)
    w.new_clip.click()
    d = app._manual_dialog
    assert d.windowFlags() & Qt.WindowType.FramelessWindowHint
    assert (34, 0xFFFFFFFE) in frame_attributes(dark=True, glass=False, mini=False, build=22000)
    assert d.title.y() < d.editor.y() and not d.password.isEnabled()
    d.title.setText("学校账号")
    qtbot.keyClick(d.title, Qt.Key.Key_Return)
    qtbot.waitUntil(d.editor.hasFocus)
    d.editor.setPlainText(ADDRESS)
    assert d.password.isVisible() and d.password.isEnabled()
    assert d.password.echoMode() == QLineEdit.EchoMode.Password
    d.password.setFocus()
    qtbot.waitUntil(lambda: app.clipboard.password_input_active)
    secret = "unique-synthetic\u200b  "
    qapp.clipboard().setText(secret)
    d.password.paste()
    assert d.password.text() == secret
    d.save_copy.click()
    preview = w.preview
    qtbot.waitUntil(
        lambda: (
            app._manual_dialog is None and preview.clip is not None and preview.clip.has_password
        )
    )
    qtbot.waitUntil(lambda: qapp.clipboard().text() == ADDRESS)
    assert not app.clipboard.password_input_active
    assert len(w.model.items) == 1 and w.model.items[0].title == "学校账号"
    assert preview.note_title.text() == "学校账号"
    assert preview.password_copy.isVisible() and preview.copy.text() == tr("Copy email")
    assert preview.address.text() == ADDRESS
    assert secret not in preview.browser.toPlainText()
    preview.password_copy.click()
    qtbot.waitUntil(lambda: qapp.clipboard().text() == secret)
    assert secret not in w.notice.text() and secret not in w.statusBar().currentMessage()
    preview.password_edit.click()
    d = app._manual_dialog
    assert not d.password.text() and d.remove_password.isVisible()
    d.password.setText("new-synthetic")
    d.save.click()
    qtbot.waitUntil(
        lambda: app._manual_dialog is None and not w.search_busy and preview.clip is not None
    )
    preview.password_copy.click()
    qtbot.waitUntil(lambda: qapp.clipboard().text() == "new-synthetic")
    preview.edit.click()
    d = app._manual_dialog
    d.editor.setPlainText("changed@example.org")
    assert not d.save.isEnabled()
    d.remove_password.click()
    assert d.save.isEnabled()
    d.editor.setFocus()
    qtbot.waitUntil(d.editor.hasFocus)
    qtbot.keyClick(d.editor, Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier)
    qtbot.waitUntil(lambda: preview.clip is not None and not preview.clip.has_password)
    assert not preview.password_copy.isVisible()
    assert w.model.items[0].preview == "changed@example.org"
    with sqlite3.connect(app.directory / "history.sqlite3") as conn:
        assert conn.execute("SELECT COUNT(*) FROM clipboard_history").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM email_passwords").fetchone()[0] == 0
        assert conn.execute("SELECT sum(captures) FROM daily_stats").fetchone()[0] == 0
    for file in app.directory.glob("history.sqlite3*"):
        assert b"unique-synthetic" not in file.read_bytes()
        assert b"new-synthetic" not in file.read_bytes()


def test_add_password_to_captured_email_and_confirm_delete(app, qtbot, qapp, fake_dpapi):
    text = f"招生办：{ADDRESS}\n工作日 9–17 时"
    app.database.submit("capture", (text, utc_now()))
    w = app.window
    preview = w.preview
    qtbot.waitUntil(lambda: preview.clip is not None)
    assert preview.email_copy.isVisible() and not preview.password_copy.isVisible()
    preview.email_copy.click()
    qtbot.waitUntil(lambda: qapp.clipboard().text() == ADDRESS)
    preview.copy.click()
    qtbot.waitUntil(lambda: qapp.clipboard().text() == text)
    preview.password_edit.click()
    d = app._manual_dialog
    d.password.setText("sample")
    d.save.click()
    qtbot.waitUntil(lambda: preview.clip is not None and preview.clip.has_password)
    assert not preview.clip.is_favorite
    for answer in (QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes):
        QTimer.singleShot(20, lambda a=answer: qapp.activeModalWidget().button(a).click())
        preview.delete.click()
        if answer == QMessageBox.StandardButton.No:
            assert preview.clip.has_password
    qtbot.waitUntil(lambda: not w.model.items)


def test_failed_encryption_keeps_draft_and_does_not_queue_it(app, qtbot, monkeypatch, fake_dpapi):
    def fail(*_):
        raise passwords.PasswordError

    monkeypatch.setattr(passwords, "protect", fail)
    app.window.new_clip.click()
    d = app._manual_dialog
    d.editor.setPlainText(ADDRESS)
    d.password.setText("sample-data")
    d.save.click()
    assert d.isVisible() and d.error.isVisible() and app._manual_job is None
    assert "sample-data" not in d.error.text() and d.password.text() == "sample-data"
    d.editor.setPlainText("new@example.com")
    assert not d.password.text()
    d.editor.setPlainText(ADDRESS + "\n密码：unsafe")
    assert not d.save.isEnabled()
    d.close_button.click()
    assert app._manual_dialog is None


def test_new_note_shortcuts_and_save_select_it_from_a_filter(app, qtbot, qapp):
    w = app.window
    w.search.setText("does not match")
    w.new_clip.click()
    d = app._manual_dialog
    assert d.account.isHidden()
    d.title.setText("Weekly meeting")
    d.editor.setPlainText("Friday at ten")
    d.editor.setFocus()
    qtbot.waitUntil(d.editor.hasFocus)
    qtbot.keyClick(d.editor, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
    qtbot.waitUntil(lambda: w.preview.clip is not None)
    assert w.preview.clip.title == "Weekly meeting"
    assert qapp.clipboard().text() == "Friday at ten"
    assert not w.search.text()
    w.activateWindow()
    qtbot.waitUntil(w.isActiveWindow)
    qtbot.keyClick(w, Qt.Key.Key_E, Qt.KeyboardModifier.ControlModifier)
    qtbot.waitUntil(lambda: app._manual_dialog is not None)
    d = app._manual_dialog
    d.title.clear()
    d.editor.setPlainText("Friday at eleven")
    d.save.click()
    qtbot.waitUntil(
        lambda: w.preview.clip is not None and w.preview.clip.content == "Friday at eleven"
    )
    assert w.preview.note_title.isHidden() and w.model.rowCount() == 1
