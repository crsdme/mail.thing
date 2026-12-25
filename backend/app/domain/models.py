from dataclasses import dataclass, field
from typing import Any


STANDARD_FIELDS = {
    "email",
    "email_status",
    "rating",
    "tags",
    "added_at",
    "first_name",
    "last_name",
    "middle_name",
    "full_name",
    "phone",
    "extra",
    "ignore",
}

UNSENDABLE_EMAIL_STATUSES: tuple[str, ...] = (
    "unsubscribed",
    "bounced",
    "bounce",
    "hard_bounce",
    "hard bounce",
    "soft_bounce",
    "soft bounce",
    "spam",
    "complained",
    "complaint",
    "invalid",
    "blocked",
    "disabled",
    "inactive",
    "deleted",
    "blacklisted",
    "rejected",
    "not available",
    "you cant send emails to this address",
    "you can't send emails to this address",
    "отписан",
    "отписка",
    "спам",
    "ошибка",
    "неактивен",
    "удален",
    "невалидный",
)


@dataclass(slots=True)
class FileInspectionResult:
    headers: list[str]
    preview_rows: list[list[str]]
    encoding: str
    delimiter: str
    suggested_mapping: dict[str, str]
    estimated_rows: int


@dataclass(slots=True)
class ImportSummary:
    file_id: int
    total_rows: int
    imported_new: int
    updated_existing: int
    merged_duplicates: int
    skipped_rows: int
    duration_ms: int


@dataclass(slots=True)
class FilterCondition:
    field: str
    operator: str
    value: Any = None


@dataclass(slots=True)
class FilterGroup:
    match: str = "AND"
    conditions: list[FilterCondition] = field(default_factory=list)
