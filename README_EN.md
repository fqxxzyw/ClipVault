# ClipVault

Your Clipboard. Your Data. Your Control.

A lightweight, privacy-first clipboard manager for Windows.

[中文](README.md) · [Validation](docs/VALIDATION_0.3.1.md) · [Windows checklist](docs/WINDOWS_CHECKLIST.md)

- **Offline and private:** local SQLite, no account, telemetry, cloud sync or API keys.
- **Find and reuse:** Chinese substring search, Code / TXT / Markdown categories, dates, favorites and pins.
- **Simple desktop workflow:** bilingual UI, dark/light themes, a content-only mini picker, highlighting and local Markdown preview.
- **Browser draft recovery:** optional extension saves drafts locally on allowed websites, with optional local synchronization to ClipVault.

Current release: [**0.6.1 Preview 1**](https://github.com/fqxxzyw/ClipVault/releases/tag/v0.6.1-preview.1). Interactive Windows acceptance remains pending.

See the [browser extension setup and privacy guide](docs/BROWSER_DRAFTS.md).

## Titled clips and email accounts in 0.7.0 development builds

Use **Ctrl+N** in either window. Enter an optional title, press Enter to move to the body, then press **Ctrl+S** to save or **Ctrl+Enter** to save and copy only the body. Edit an existing text clip with the pencil or **Ctrl+E**. Search terms can span title and body. Recopying the same content preserves its title.

Open **Email** in the sidebar to see addresses from plain text or choose **New email**. A single unambiguous address enables a dedicated password field. Select an existing email to add a password or copy the address and password separately. Leave the new password blank to keep the old one, or check the removal option and save. In the mini window, right-click an email to open it.

[Editor](screenshots/notes-editor.png) · [Email actions](screenshots/email-actions.png) · Captured with Qt offscreen on Linux, using sample data and simulated Windows password availability.

**Upgrade**. First use upgrades schema v5 to v6 and rebuilds the search index. Existing plain-text addresses are recognized, preserving clips, favorites and pins. Older versions cannot open the upgraded database. For a reversible trial, exit ClipVault and back up its entire data directory first, or use a separate `--data-dir`.


## Windows 11 desktop refresh

Window controls now share the toolbar. Drag its empty area to move the window or double-click to maximize and restore.

![ClipVault in dark mode](screenshots/fluent-dark.png)

[Light mode](screenshots/fluent-light.png) · [Grid selection](screenshots/fluent-grid.png) · [Settings](screenshots/fluent-settings.png) · [Mini picker](screenshots/fluent-mini.png) · [Browser drafts](screenshots/fluent-drafts.png)

These screenshots show the Chinese interface rendered by Qt on Windows with sample clips in a temporary profile. The global shortcut hint was hidden during capture.

Press **Ctrl+F** to search, **Ctrl+N** to create a clip, or **F5** to refresh history. Right-click a clip to copy, pin or favorite it.

### Start at sign-in

Keep the app in a permanent folder. In Settings, enable startup and save. After moving the app, save again to register its new path. If Windows has disabled ClipVault, use the Windows startup apps button to enable it. Look for the tray icon after signing in.

## Features and workflow

Copy in another application. ClipVault captures clipboard change events and saves locally. Select a main-window record to inspect it; double-click, press Enter or click Copy to restore it, then use Ctrl+V in the destination app. Content is never executed and paste is never injected.

| Feature | Behavior |
| --- | --- |
| Manual clips | Create a clip from the main or mini window and save or save-and-copy. Favorites are enabled by default to protect against cleanup; manual saves work while monitoring is paused |
| List / grid and batch copy | Select multiple loaded items in either window; texts are joined in display order with blank lines. See image compatibility below |
| Deferred ordering | Reused items retain their position until all panels are hidden; reuse statistics update immediately |
| Search and categories | Literal multi-term AND search, Chinese substring fallback, Code group (Python/JS/JSON/Shell/SQL), TXT, Markdown, URLs, images and files |
| Dates | All, today, last 7/30 days or custom inclusive local dates; based on last copied time |
| Markdown | Rendered/source view; **Copy Markdown** keeps the original, **Copy plain text** removes Markdown formatting. Plain text can be explicitly marked as Markdown and the type persists |
| Mini picker | Normal drag movement and edge/corner resizing, saved geometry, topmost pin, independent 40–100% opacity and glass menu; pinned copying stays visible; Markdown copy modes and paging |
| HTML / languages | Static HTML/source view; 24 code/config languages including C/C++/C#, TypeScript, Java, Go, Rust, PHP, Kotlin and Swift; manual selector and Auto detect reclassification |
| Emoji | Offline common emoji; click or Space to copy, with history recording when active |
| Images | Local PNG storage, thumbnails, proportional preview, original-image copy and SHA-256 deduplication; deletion also removes image data |
| Files | Save local file paths, display consistent file icons, copy paths as text. No file contents are read, uploaded, moved or restored as copy/cut operations |
| Favorites and pins | Separate navigation, persistent flags and protection from automatic cleanup/ordinary-history clearing |
| Statistics | Captured copy events, ClipVault reuse events, copied characters/lines/common emoji, images and file selections; date period and confirmed reset |
| Settings | System/Chinese/English language, dark/light, font, opacity, shortcut, startup, notifications and retention; apply on save |
| Motion | Interruptible 220ms page slide/fade and list transitions; smooth pointer-following glass highlights, hover/pressed/focus states; reduced-motion setting and Windows client-area animation preference |

Counters start with this version, not inferred from old history. Repeated copies count as events while history deduplicates. Paused or filtered copies are excluded. Character counts use Python Unicode length, lines use `splitlines()`. Common ZWJ/skin-tone/flag emoji sequences count together; this is not complete Unicode grapheme segmentation. **Paste count is unavailable:** the clipboard provides no paste event and this app does not record keyboard input. Reuse is never presented as a paste count. Only local numeric aggregates are stored.

## Shortcuts

| Action | Result |
| --- | --- |
| Ctrl+Shift+V | Native Windows global toggle; configurable combination and full/mini target |
| Up / Down, Enter | Select and copy; keyboard/default copying preserves original Markdown |
| Esc | Hide quick panel; main-window minimize fallback without a tray; mini always hides |
| Alt+F in mini | Return to full window |
| Normal drag / edge drag in mini | Move / resize without Alt; dragging does not copy |
| Tab / Shift+Tab, Space | Keyboard navigation and button activation |

Auto-hide applies to quick panels and unpinned mini windows. Pinned copying and focus loss keep the picker visible; Esc/Close can still hide it. Closing normally hides to the tray, with optional quit-on-close; without a tray, closing the main window exits. Startup never reads the existing clipboard.

## Install from source

Target: Windows 10/11 x64, Python 3.11+. Installation/building may need internet; the installed core works offline.

```powershell
git clone https://github.com/fqxxzyw/ClipVault.git
cd ClipVault
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m clipvault
# Start in the tray
.\.venv\Scripts\pythonw.exe -m clipvault --background
```

Runtime-only installation: `pip install -e .`. User data: `%LOCALAPPDATA%\ClipVault\history.sqlite3` and `settings.json`, outside the source tree; images are stored in SQLite too. Settings opens the data folder. `--data-dir` supports isolated profiles. Linux uses `$XDG_DATA_HOME/ClipVault` or `~/.local/share/ClipVault`; hotkeys/startup integration are Windows-only.

Download the standalone EXE or complete Windows ZIP from the [0.6.1 Preview 1 release](https://github.com/fqxxzyw/ClipVault/releases/tag/v0.6.1-preview.1). Extract the entire ZIP if using the folder edition. Licenses and SHA-256 checksums are included as release assets.

## Privacy and limits

Only the **dedicated password field** uses [current-user Windows DPAPI](https://learn.microsoft.com/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata). Protected bytes live in a separate table. An unavailable provider disables storage with no plaintext fallback. Typically the same Windows user and machine are needed for recovery. Keep independent backups. Processes running as that user can also decrypt the data.

Titles, bodies and email addresses remain plaintext. Manual entry rejects some explicit password fields, but detection is incomplete. Pause monitoring before copying passwords from other applications. The app cannot retroactively protect text previously captured.

Only **Copy password** decrypts the secret. It bypasses normal history, search, cleanup transformations, batch copies and statistics. ClipVault requests [exclusion from Windows clipboard history and sync](https://learn.microsoft.com/windows/win32/dataxchg/clipboard-formats#cloud-clipboard-and-clipboard-history-formats). After 30 seconds or on normal exit, the app attempts to clear only its own password copy. Other applications can read the plaintext clipboard during this interval. A crash can leave the copy in place.

Batch copy supports up to 100 clips and 40 MiB of image data. Image-only batches provide separate PNG files and rich HTML; mixed batches provide HTML plus a plain-text fallback. Destination applications must support the format. For file pastes, temporary PNGs are retained in `clipboard-cache` for at least seven days and expired batches are removed on a subsequent multiple-image file copy; deleting history does not remove these cached files.

Text limit: **100,000 characters**, preview: **20,000**; Details keeps full content. Blank, NUL and invalid surrogate text is skipped; Windows CRLF becomes LF. Images: **16,000,000 pixels**, **8192 per side**, **8 MiB PNG**. Files: **100 paths** and 100,000 total path characters per event. No animated-image sequences, OCR or file-content indexing.

Default secret heuristics recognize common keys, password fields and tokens, with false positives and false negatives. **Images have no sensitive-content detection**; paths can disclose private information. Disable image/file capture in Settings or pause before confidential copies. SQLite and images are unencrypted. `secure_delete` and WAL checkpoints do not guarantee secure erasure from SSDs, snapshots or backups.

Cleanup supports never/7/30/90 days and ordinary-history count limits; favorites, pins and emails with passwords are protected. Deleting an account with a password requires confirmation. Deleting or clearing ordinary history removes linked images. Many images can consume considerable disk space; adjust retention. Statistics reset requires separate confirmation.

HTML uses local Qt rich text, not a full browser: scripts, external resources and navigation are disabled. Common text/styles/tables work; Flex/Grid, web animations and interaction do not. Recognition remains conservative; ambiguous clips can be assigned manually.

Documented DWM APIs request Windows 11 dark captions, rounded system corners and Mica/Acrylic. The mini picker also draws translucent glass, soft light and reflective borders. Native Windows 11 blur requires physical-desktop verification; other platforms fall back to translucent styling, not Apple's optical liquid-glass refraction. Reduced motion disables custom page slides and animated highlights; idle windows have no animation timer.

No external network requests, accounts or telemetry. Optional browser draft sync uses an authenticated localhost connection. Markdown denies network, local, relative and data image resources, disables embedded HTML and does not open links. Explicit HTTP(S) browser actions may cause the user's browser to connect. Clipboard code is never run; content is never logged or included in exceptions.

Chinese short/special searches use parameterized LIKE and may scan history. The default ordinary-history limit is 5,000; immediate queries over hundreds of thousands of clips are not promised. Longer ASCII terms can use FTS5 trigram candidates plus literal validation. Database/classification/PNG work is serialized in a QThread; UI results use signals, 180ms search debounce and 50-row pages.

Native Windows clipboard image/file MIME, physical keyboard, tray, startup, displays/DPI and reduced-motion behavior still need desktop checks. Linux offscreen tests cannot replace them. Emoji appearance depends on OS fonts (Segoe UI Emoji on Windows); missing glyphs fall back to readable names while copying the original emoji. Linux graphical desktop support is not a release target.

## Build an EXE

```powershell
powershell -ExecutionPolicy Bypass -File scripts/build_windows.ps1
# Or use an existing environment
.\.venv\Scripts\python.exe scripts/build.py
.\.venv\Scripts\python.exe scripts/smoke_bundle.py
```

Default: `dist/ClipVault/ClipVault.exe` plus dependencies, windowed onedir, Qt plugins/icons, Pygments and notices. Linux cannot cross-build a Windows EXE; `--allow-linux` makes a Linux verification bundle only. CI also builds and performs an isolated startup/exit check of the `--onefile` executable. Isolated startup checks validate window, database, highlighting, Markdown, image storage/readback and exit without reading the real clipboard.

## Architecture and testing

`core/`: events, native hotkeys, classification/privacy. `database/`: SQLite migrations, FTS and parameterized queries. `services/`: serialized worker, cleanup and safe Markdown conversion. `ui/`: main/mini, preview, tools pages, offline translation and interruptible motion. `utils/`: settings, user paths and HKCU startup. Runtime dependencies: PySide6 and Pygments only.

```powershell
ruff check .
ruff format --check .
$env:QT_QPA_PLATFORM="offscreen"
python -m pytest -q
python -m clipvault --smoke-test
python scripts/capture_screenshots.py --offscreen
```

See GitHub Actions for automated test results; interactive Windows desktop checks remain separate. Use the [checklist](docs/WINDOWS_CHECKLIST.md), `QT_QPA_PLATFORM=windows` and `CLIPVAULT_DESKTOP_TESTS=1` for native checks. CI checks Ubuntu Python 3.11/3.12 and builds, smoke-checks and uploads the Windows onedir and onefile bundles. It does not assume an interactive runner. See [validation](docs/VALIDATION_0.3.1.md) and actual Actions.

## Contribute and license

Send small, reproducible issues/PRs. Use disposable profiles and public samples, include test commands and actual UI screenshots, and never commit private clips/images/paths or credentials. See [release instructions](docs/RELEASE.md).

[MIT](LICENSE) covers project code; dependencies retain their licenses. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Bundles include LGPL/GPL text and corresponding third-party notices.

### Automatic copied-text cleanup (0.3.1)

Enable **Settings → Privacy & history → Automatically clean copied text**, then save; disabled by default.
New history and text reused from history lose U+200B, BOM, U+2060, U+180E and invalid control characters. Each Unicode space is replaced with one ordinary space. Deduplication and privacy checks run on cleaned text.
Indentation, tabs, line endings, space counts, Chinese, emoji joiners and variation selectors survive. Images and file paths are untouched. Existing history is not rewritten, and external clipboard ownership is unchanged: copy the cleaned item from ClipVault to use it elsewhere.
HTML entities, Markdown fences, stars, line numbers and literal `ZWSP` letters remain intact. Cleanup never guesses indentation, formats or executes code.
