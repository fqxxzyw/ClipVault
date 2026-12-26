from dataclasses import dataclass
from datetime import UTC, datetime

from clipvault.core.languages import CODE_LABELS, CODE_TYPES

CONTENT_TYPES = ("text", "email", "url", *CODE_TYPES, "markdown", "image", "files")
TYPE_LABELS = {
    "text": "TXT",
    "email": "Email",
    "url": "URL",
    **CODE_LABELS,
    "markdown": "Markdown",
    "image": "Image",
    "files": "Files",
}
MAX_TEXT_LENGTH = 100_000
MAX_TITLE_LENGTH = 120
PAGE_SIZE = 50


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds")


@dataclass(frozen=True, slots=True)
class Clip:
    id: int
    content: str
    content_hash: str
    content_type: str
    created_at: str
    updated_at: str
    is_favorite: bool
    is_pinned: bool
    title: str = ""
    has_password: bool = False

    @classmethod
    def from_row(cls, row) -> "Clip":
        data = dict(row)
        data["is_favorite"] = bool(data["is_favorite"])
        data["is_pinned"] = bool(data["is_pinned"])
        data["has_password"] = bool(data.get("has_password"))
        return cls(**data)


@dataclass(frozen=True, slots=True)
class ClipSummary:
    id: int
    preview: str
    content_type: str
    updated_at: str
    char_count: int
    is_favorite: bool
    is_pinned: bool
    thumbnail: bytes | None = None
    title: str = ""
    has_password: bool = False


@dataclass(frozen=True, slots=True)
class ManualEntry:
    content: str
    favorite: bool
    title: str = ""
    clip_id: int | None = None
    protected_password: bytes | None = None
    remove_password: bool = False


@dataclass(frozen=True, slots=True)
class SearchRequest:
    query: str = ""
    content_type: str = "all"
    scope: str = "all"
    newest_first: bool = True
    offset: int = 0
    limit: int = PAGE_SIZE
    date_from: str = ""
    date_to: str = ""


@dataclass(frozen=True, slots=True)
class SearchPage:
    items: list[ClipSummary]
    has_more: bool
    total: int
    matching: int
    search_mode: str
