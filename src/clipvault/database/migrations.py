import sqlite3

from clipvault.core.classifier import email_address

SCHEMA_VERSION = 6


def migrate(connection: sqlite3.Connection) -> bool:
    """Apply transactional migrations; future versions must never be downgraded."""
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version > SCHEMA_VERSION:
        raise sqlite3.DatabaseError("Database version is newer than this application")
    try:
        connection.execute("BEGIN IMMEDIATE")
        if version < 1:
            connection.execute("""
                CREATE TABLE clipboard_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL,
                    content_hash TEXT NOT NULL UNIQUE,
                    content_type TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    is_favorite INTEGER NOT NULL DEFAULT 0 CHECK(is_favorite IN (0, 1))
                )
            """)
            connection.execute("PRAGMA user_version = 1")
        if version < 2:
            connection.execute(
                "ALTER TABLE clipboard_history ADD COLUMN is_pinned INTEGER NOT NULL "
                "DEFAULT 0 CHECK(is_pinned IN (0, 1))"
            )
            connection.execute("PRAGMA user_version = 2")
        if version < 3:
            connection.execute("""
                CREATE TABLE clipboard_assets (
                    clip_id INTEGER PRIMARY KEY REFERENCES clipboard_history(id) ON DELETE CASCADE,
                    png BLOB NOT NULL,
                    thumbnail BLOB NOT NULL
                )
            """)
            connection.execute("""
                CREATE TABLE daily_stats (
                    day TEXT PRIMARY KEY,
                    captures INTEGER NOT NULL DEFAULT 0,
                    reuses INTEGER NOT NULL DEFAULT 0,
                    characters INTEGER NOT NULL DEFAULT 0,
                    lines INTEGER NOT NULL DEFAULT 0,
                    emoji INTEGER NOT NULL DEFAULT 0,
                    images INTEGER NOT NULL DEFAULT 0,
                    files INTEGER NOT NULL DEFAULT 0
                )
            """)
            connection.execute("PRAGMA user_version = 3")
        if version < 4:
            # v4 records may carry additional code-language identifiers unknown to v3 apps.
            connection.execute("PRAGMA user_version = 4")
        if version < 5:
            connection.execute("""
                CREATE TABLE browser_drafts (
                    draft_id TEXT PRIMARY KEY,
                    origin TEXT NOT NULL,
                    page_path TEXT NOT NULL,
                    text TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    revision INTEGER NOT NULL CHECK(revision > 0)
                )
            """)
            connection.execute("PRAGMA user_version = 5")
        if version < 6:
            connection.execute(
                "ALTER TABLE clipboard_history ADD COLUMN title TEXT NOT NULL DEFAULT ''"
            )
            connection.execute("""
                CREATE TABLE email_passwords (
                    clip_id INTEGER PRIMARY KEY REFERENCES clipboard_history(id) ON DELETE CASCADE,
                    protected BLOB NOT NULL CHECK(typeof(protected)='blob' AND length(protected)>0)
                )
            """)
            connection.create_function("email_address", 1, email_address)
            connection.execute(
                "UPDATE clipboard_history SET content_type='email' WHERE content_type='text' "
                "AND instr(content, '@') > 0 AND email_address(content) <> ''"
            )
            # The old index only covered the body. Its triggers would omit titles.
            for action in ("insert", "delete", "update"):
                connection.execute(f"DROP TRIGGER IF EXISTS history_fts_{action}")
            connection.execute("DROP TABLE IF EXISTS history_fts")
            connection.execute("PRAGMA user_version = 6")
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_browser_drafts_time ON browser_drafts(updated_at DESC)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_history_time ON "
            "clipboard_history(is_pinned DESC, updated_at DESC, id DESC)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_history_favorite ON "
            "clipboard_history(is_favorite, updated_at DESC)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_history_type ON "
            "clipboard_history(content_type, updated_at DESC)"
        )
        connection.commit()
    except sqlite3.Error:
        connection.rollback()
        raise
    # FTS is optional. Trigram is supported by SQLite >= 3.34; LIKE works without it.
    try:
        with connection:
            existed = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE name = 'history_fts'"
            ).fetchone()
            connection.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS history_fts USING "
                "fts5(content, title, content='clipboard_history', content_rowid='id', "
                "tokenize='trigram')"
            )
            connection.execute("""
                CREATE TRIGGER IF NOT EXISTS history_fts_insert AFTER INSERT ON clipboard_history
                BEGIN INSERT INTO history_fts(rowid, content, title)
                VALUES (new.id, new.content, new.title); END
            """)
            connection.execute("""
                CREATE TRIGGER IF NOT EXISTS history_fts_delete AFTER DELETE ON clipboard_history
                BEGIN INSERT INTO history_fts(history_fts, rowid, content, title)
                VALUES ('delete', old.id, old.content, old.title); END
            """)
            connection.execute("""
                CREATE TRIGGER IF NOT EXISTS history_fts_update
                AFTER UPDATE OF content, title ON clipboard_history
                WHEN new.content <> old.content OR new.title <> old.title
                BEGIN
                    INSERT INTO history_fts(history_fts, rowid, content, title)
                    VALUES ('delete', old.id, old.content, old.title);
                    INSERT INTO history_fts(rowid, content, title)
                    VALUES (new.id, new.content, new.title);
                END
            """)
            if not existed:
                connection.execute("INSERT INTO history_fts(history_fts) VALUES ('rebuild')")
        return True
    except sqlite3.OperationalError as error:
        # Only absence of FTS/trigram is optional; corruption/I/O errors must surface.
        if "no such module" not in str(error) and "no such tokenizer" not in str(error):
            raise
        return False
