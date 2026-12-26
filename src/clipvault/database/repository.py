import hashlib
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

from clipvault.core.classifier import classify, email_address
from clipvault.core.languages import CODE_TYPES
from clipvault.core.privacy import sensitive_reason, validate_capture
from clipvault.database.migrations import migrate
from clipvault.database.models import (
    CONTENT_TYPES,
    MAX_TEXT_LENGTH,
    MAX_TITLE_LENGTH,
    Clip,
    ClipSummary,
    ManualEntry,
    SearchPage,
    SearchRequest,
    utc_now,
)
from clipvault.services.search import can_use_trigram, fts_expression, like_pattern, terms_for

_HAS_PASSWORD = "EXISTS(SELECT 1 FROM email_passwords WHERE clip_id = clipboard_history.id)"
_ORDINARY = f"is_favorite = 0 AND is_pinned = 0 AND NOT {_HAS_PASSWORD}"


class DuplicateClip(ValueError):
    """Editing must never merge two clips or silently replace an existing password."""


class Repository:
    """One connection per owner thread. UI access is through DatabaseService only."""

    def __init__(self, path: Path | str, *, busy_timeout_ms: int = 2500):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(str(self.path), timeout=busy_timeout_ms / 1000)
        try:
            self.connection.row_factory = sqlite3.Row
            self.connection.execute(f"PRAGMA busy_timeout = {int(busy_timeout_ms)}")
            self.connection.execute("PRAGMA foreign_keys = ON")
            self.connection.execute("PRAGMA journal_mode = WAL")
            self.connection.execute("PRAGMA synchronous = NORMAL")
            self.connection.execute("PRAGMA secure_delete = ON")
            self.fts_available = migrate(self.connection)
        except Exception:
            self.connection.close()
            raise

    def upsert(
        self, content: str, captured_at: str | None = None, *, favorite: bool = False
    ) -> Clip:
        if not content.strip() or len(content) > MAX_TEXT_LENGTH:
            raise ValueError("Content is blank or exceeds the capture limit")
        with self.connection:
            return self._insert_text(content, captured_at or utc_now(), favorite)

    def _insert_text(self, content: str, timestamp: str, favorite: bool, title: str = ""):
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
        self.connection.execute(
            """
            INSERT INTO clipboard_history
            (content, content_hash, content_type, created_at, updated_at, is_favorite, title)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(content_hash) DO UPDATE SET
                updated_at = MAX(updated_at, excluded.updated_at),
                is_favorite = MAX(is_favorite, excluded.is_favorite),
                title = CASE WHEN excluded.title = '' THEN title ELSE excluded.title END
        """,
            (content, digest, classify(content), timestamp, timestamp, int(favorite), title),
        )
        row = self.connection.execute(
            f"SELECT *, {_HAS_PASSWORD} AS has_password FROM clipboard_history "
            "WHERE content_hash = ?",
            (digest,),
        ).fetchone()
        return Clip.from_row(row)

    def save_manual(self, entry: ManualEntry) -> Clip:
        text, title = entry.content, entry.title.strip()
        protected = entry.protected_password
        if (
            type(entry.favorite) is not bool
            or not validate_capture(text, filter_sensitive=False).allowed
            or len(title) > MAX_TITLE_LENGTH
            or (title and (len(title.splitlines()) != 1 or "\0" in title))
            or sensitive_reason(text) == "password_field"
            or sensitive_reason(title) == "password_field"
            or (protected is not None and (not isinstance(protected, bytes) or not protected))
            or (entry.remove_password and (protected is not None or entry.clip_id is None))
        ):
            raise ValueError("Invalid entry")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            if entry.clip_id is None:
                clip = self._insert_text(text, utc_now(), entry.favorite, title)
                if protected and clip.has_password:
                    raise DuplicateClip
                clip_id, kind = clip.id, clip.content_type
            else:
                clip = self.get(entry.clip_id)
                if not clip or clip.content_type in {"image", "files"}:
                    raise ValueError("Clip unavailable")
                clip_id = clip.id
                kind = clip.content_type if text == clip.content else classify(text)
                if (
                    clip.has_password
                    and not entry.remove_password
                    and (kind != "email" or email_address(clip.content) != email_address(text))
                ):
                    raise ValueError("Remove the password before changing the address")
                digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
                if self.connection.execute(
                    "SELECT 1 FROM clipboard_history WHERE content_hash = ? AND id <> ?",
                    (digest, clip_id),
                ).fetchone():
                    raise DuplicateClip
                self.connection.execute(
                    "UPDATE clipboard_history SET title=?, content=?, content_hash=?, "
                    "content_type=?, is_favorite=?, updated_at=? WHERE id=?",
                    (title, text, digest, kind, int(entry.favorite), utc_now(), clip_id),
                )
            if protected:
                if kind != "email" or not email_address(text):
                    raise ValueError("An email is required")
                self.connection.execute(
                    "INSERT INTO email_passwords(clip_id, protected) VALUES (?, ?) "
                    "ON CONFLICT(clip_id) DO UPDATE SET protected=excluded.protected",
                    (clip_id, protected),
                )
            elif entry.remove_password:
                self.connection.execute("DELETE FROM email_passwords WHERE clip_id=?", (clip_id,))
            return self.get(clip_id)

    def protected_password(self, clip_id: int) -> bytes | None:
        row = self.connection.execute(
            "SELECT protected FROM email_passwords WHERE clip_id=?", (clip_id,)
        ).fetchone()
        return row[0] if row else None

    def get(self, clip_id: int) -> Clip | None:
        row = self.connection.execute(
            f"SELECT *, {_HAS_PASSWORD} AS has_password FROM clipboard_history WHERE id = ?",
            (clip_id,),
        ).fetchone()
        return Clip.from_row(row) if row else None

    def set_flag(self, clip_id: int, flag: str, value: bool) -> Clip | None:
        if flag not in {"is_favorite", "is_pinned"}:
            raise ValueError("Unknown flag")
        with self.connection:
            self.connection.execute(
                f"UPDATE clipboard_history SET {flag} = ? WHERE id = ?", (int(value), clip_id)
            )
        return self.get(clip_id)

    def set_type(self, clip_id: int, kind: str):
        if kind == "auto":
            clip = self.get(clip_id)
            if clip is None:
                return
            kind = classify(clip.content)
        if kind not in (*CODE_TYPES, "text", "markdown", "url", "email"):
            raise ValueError("Unsupported language")
        if kind == "email":
            clip = self.get(clip_id)
            if not clip or not email_address(clip.content):
                raise ValueError("Invalid email")
        with self.connection:
            self.connection.execute(
                "UPDATE clipboard_history SET content_type = ? WHERE id = ? "
                "AND content_type NOT IN ('image','files','url') "
                f"AND NOT {_HAS_PASSWORD}",
                (kind, clip_id),
            )

    def touch(self, clip_id: int, timestamp: str | None = None) -> None:
        with self.connection:
            self.connection.execute(
                "UPDATE clipboard_history SET updated_at = MAX(updated_at, ?) WHERE id = ?",
                (timestamp or utc_now(), clip_id),
            )

    def mark_markdown(self, clip_id: int) -> None:
        with self.connection:
            self.connection.execute(
                "UPDATE clipboard_history SET content_type = 'markdown' "
                "WHERE id = ? AND content_type = 'text'",
                (clip_id,),
            )

    def delete(self, clip_id: int) -> int:
        with self.connection:
            return self.connection.execute(
                "DELETE FROM clipboard_history WHERE id = ?", (clip_id,)
            ).rowcount

    def count(self) -> int:
        return self.connection.execute("SELECT COUNT(*) FROM clipboard_history").fetchone()[0]

    def save_browser_draft(self, draft: dict, *, retention_days: int = 30) -> None:
        with self.connection:
            self.connection.execute(
                """
                INSERT INTO browser_drafts
                  (draft_id, origin, page_path, text, created_at, updated_at, revision)
                VALUES (:id, :origin, :path, :text, :created_at, :updated_at, :revision)
                ON CONFLICT(draft_id) DO UPDATE SET
                  origin = excluded.origin, page_path = excluded.page_path,
                  text = excluded.text, updated_at = excluded.updated_at,
                  revision = excluded.revision
                WHERE excluded.revision > browser_drafts.revision
                """,
                draft,
            )
            self._cleanup_browser_drafts(retention_days)
            self.connection.execute(
                "DELETE FROM browser_drafts WHERE draft_id IN "
                "(SELECT draft_id FROM browser_drafts ORDER BY updated_at DESC "
                "LIMIT -1 OFFSET 2000)"
            )

    def _cleanup_browser_drafts(self, retention_days: int):
        if retention_days:
            cutoff = (datetime.now(UTC) - timedelta(days=retention_days)).isoformat(
                timespec="microseconds"
            )
            self.connection.execute("DELETE FROM browser_drafts WHERE updated_at < ?", (cutoff,))

    def cleanup_browser_drafts(self, retention_days: int):
        with self.connection:
            self._cleanup_browser_drafts(retention_days)

    def browser_drafts(self, query: str = ""):
        where = ""
        values = ()
        if query.strip():
            where = " WHERE text LIKE ? ESCAPE '\\' OR origin LIKE ? ESCAPE '\\'"
            pattern = like_pattern(query.strip())
            values = (pattern, pattern)
        rows = self.connection.execute(
            "SELECT draft_id, origin, page_path, substr(text, 1, 160) AS preview, "
            "created_at, updated_at FROM browser_drafts"
            + where
            + " ORDER BY updated_at DESC LIMIT 2000",
            values,
        ).fetchall()
        return [dict(row) for row in rows]

    def browser_draft(self, draft_id: str):
        row = self.connection.execute(
            "SELECT draft_id, origin, page_path, text, created_at, updated_at "
            "FROM browser_drafts WHERE draft_id = ?",
            (draft_id,),
        ).fetchone()
        return dict(row) if row else None

    def delete_browser_draft(self, draft_id: str):
        with self.connection:
            return self.connection.execute(
                "DELETE FROM browser_drafts WHERE draft_id = ?", (draft_id,)
            ).rowcount

    def clear_browser_drafts(self):
        with self.connection:
            return self.connection.execute("DELETE FROM browser_drafts").rowcount

    def search(self, request: SearchRequest) -> SearchPage:
        if request.content_type not in (*CONTENT_TYPES, "all", "code"):
            raise ValueError("Unknown content type")
        if request.scope not in {"all", "favorites", "pinned", "email"}:
            raise ValueError("Unknown scope")
        conditions, values = [], []
        if request.content_type == "code":
            conditions.append("content_type IN (" + ",".join("?" for _ in CODE_TYPES) + ")")
            values.extend(CODE_TYPES)
        elif request.content_type != "all":
            conditions.append("content_type = ?")
            values.append(request.content_type)
        if request.date_from:
            datetime.fromisoformat(request.date_from)
            conditions.append("updated_at >= ?")
            values.append(request.date_from)
        if request.date_to:
            datetime.fromisoformat(request.date_to)
            conditions.append("updated_at < ?")
            values.append(request.date_to)
        if request.scope == "email":
            conditions.append("content_type = 'email'")
        elif request.scope != "all":
            conditions.append(
                "is_favorite = 1" if request.scope == "favorites" else "is_pinned = 1"
            )
        terms = terms_for(request.query)
        mode = "browse"
        if self.fts_available and can_use_trigram(terms):
            conditions.append("id IN (SELECT rowid FROM history_fts WHERE history_fts MATCH ?)")
            values.append(fts_expression(terms))
            mode = "fts5"
        if terms:
            # Also verify literal substrings so FTS and fallback have identical semantics.
            for term in terms:
                conditions.append("(content LIKE ? ESCAPE '\\' OR title LIKE ? ESCAPE '\\')")
                values.extend([like_pattern(term)] * 2)
            if mode != "fts5":
                mode = "like"
        where = " WHERE " + " AND ".join(conditions) if conditions else ""
        order = "DESC" if request.newest_first else "ASC"
        limit = min(max(request.limit, 1), 200)
        rows = self.connection.execute(
            f"SELECT id, title, {_HAS_PASSWORD} AS has_password, "
            "substr(content, 1, 180) AS preview, content_type, updated_at, "
            "length(content) AS char_count, is_favorite, is_pinned FROM clipboard_history"
            + where
            + f" ORDER BY is_pinned DESC, updated_at {order}, id {order} LIMIT ? OFFSET ?",
            (*values, limit + 1, max(request.offset, 0)),
        ).fetchall()
        matching = self.connection.execute(
            "SELECT COUNT(*) FROM clipboard_history" + where, values
        ).fetchone()[0]
        items = [
            ClipSummary(
                **{
                    **dict(row),
                    "is_favorite": bool(row["is_favorite"]),
                    "is_pinned": bool(row["is_pinned"]),
                    "has_password": bool(row["has_password"]),
                    "thumbnail": self.thumbnail_data(row["id"])
                    if row["content_type"] == "image"
                    else None,
                }
            )
            for row in rows[:limit]
        ]
        return SearchPage(items, len(rows) > limit, self.count(), matching, mode)

    def cleanup(self, retention_days: int, max_history: int, *, now: datetime | None = None) -> int:
        """Favorites, pins and accounts with passwords survive ordinary cleanup."""
        removed = 0
        with self.connection:
            if retention_days:
                cutoff = ((now or datetime.now(UTC)) - timedelta(days=retention_days)).isoformat(
                    timespec="microseconds"
                )
                removed += self.connection.execute(
                    f"DELETE FROM clipboard_history WHERE {_ORDINARY} AND updated_at < ?",
                    (cutoff,),
                ).rowcount
            removed += self.connection.execute(
                "DELETE FROM clipboard_history WHERE id IN (SELECT id FROM clipboard_history "
                f"WHERE {_ORDINARY} ORDER BY updated_at DESC, id DESC "
                "LIMIT -1 OFFSET ?)",
                (max(max_history, 1),),
            ).rowcount
        return removed

    def clear_ordinary(self) -> int:
        with self.connection:
            count = self.connection.execute(
                f"DELETE FROM clipboard_history WHERE {_ORDINARY}"
            ).rowcount
        self.connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        return count

    def close(self) -> None:
        self.connection.close()

    def upsert_rich(
        self, kind: str, content: str, digest: str, png: bytes | None, timestamp: str, thumbnail=b""
    ):
        if kind not in {"image", "files"}:
            raise ValueError("Unsupported payload")
        with self.connection:
            self.connection.execute(
                "INSERT INTO clipboard_history(content, content_hash, content_type, "
                "created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?) ON CONFLICT(content_hash) DO UPDATE SET "
                "updated_at = MAX(updated_at, excluded.updated_at)",
                (content, digest, kind, timestamp, timestamp),
            )
            clip = Clip.from_row(
                self.connection.execute(
                    "SELECT * FROM clipboard_history WHERE content_hash = ?", (digest,)
                ).fetchone()
            )
            if png is not None:
                self.connection.execute(
                    "INSERT OR IGNORE INTO clipboard_assets(clip_id, png, thumbnail) "
                    "VALUES (?, ?, ?)",
                    (clip.id, png, thumbnail),
                )
        return clip

    def image_data(self, clip_id: int) -> bytes | None:
        row = self.connection.execute(
            "SELECT png FROM clipboard_assets WHERE clip_id = ?", (clip_id,)
        ).fetchone()
        return bytes(row[0]) if row else None

    def thumbnail_data(self, clip_id):
        row = self.connection.execute(
            "SELECT thumbnail FROM clipboard_assets WHERE clip_id = ?", (clip_id,)
        ).fetchone()
        return bytes(row[0]) if row else None

    def record_stat(self, text: str = "", *, reuse=False, kind="text", day=None):
        from clipvault.core.emoji import emoji_count

        day = day or datetime.now().date().isoformat()
        values = (
            int(not reuse),
            int(reuse),
            len(text) if not reuse and kind not in {"image", "files"} else 0,
            len(text.splitlines()) if text and not reuse and kind not in {"image", "files"} else 0,
            emoji_count(text) if not reuse and kind not in {"image", "files"} else 0,
            int(not reuse and kind == "image"),
            int(not reuse and kind == "files"),
        )
        with self.connection:
            self.connection.execute(
                "INSERT INTO daily_stats(day, captures, reuses, characters, lines, "
                "emoji, images, files) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(day) DO UPDATE SET "
                "captures=captures+excluded.captures, reuses=reuses+excluded.reuses, "
                "characters=characters+excluded.characters, lines=lines+excluded.lines, "
                "emoji=emoji+excluded.emoji, images=images+excluded.images, "
                "files=files+excluded.files",
                (day, *values),
            )

    def statistics(self, date_from="", date_to="") -> dict:
        conditions, values = [], []
        for field, value in (("day >= ?", date_from), ("day < ?", date_to)):
            if value:
                conditions.append(field)
                values.append(value[:10])
        where = " WHERE " + " AND ".join(conditions) if conditions else ""
        row = self.connection.execute(
            "SELECT COALESCE(SUM(captures),0) captures, COALESCE(SUM(reuses),0) reuses, "
            "COALESCE(SUM(characters),0) characters, COALESCE(SUM(lines),0) lines, "
            "COALESCE(SUM(emoji),0) emoji, COALESCE(SUM(images),0) images, "
            "COALESCE(SUM(files),0) files FROM daily_stats" + where,
            values,
        ).fetchone()
        return dict(row)

    def reset_statistics(self):
        with self.connection:
            self.connection.execute("DELETE FROM daily_stats")
