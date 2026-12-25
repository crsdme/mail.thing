from datetime import datetime
import json
from pathlib import Path
import re
import time
from typing import Any, BinaryIO

from app.core.config import settings
from app.core.database import Database
from app.domain.email_validator import classify_email_error
from app.domain.exceptions import NotFoundError, ValidationError
from app.domain.models import ImportSummary, STANDARD_FIELDS
from app.infrastructure.parsers.registry import ParserRegistry
from app.infrastructure.repositories.customer_repository import CustomerRepository
from app.infrastructure.repositories.file_repository import FileRepository
from app.infrastructure.storage import FileStorage


EMAIL_CLEAN_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DATE_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",
    "%d.%m.%Y %H:%M:%S",
    "%d.%m.%Y %H:%M",
    "%d.%m.%Y",
    "%d/%m/%Y %H:%M:%S",
    "%d/%m/%Y",
)


def _split_full_name(raw: str) -> tuple[str | None, str | None, str | None]:
    parts = [p for p in raw.strip().split() if p]
    if not parts:
        return None, None, None
    if len(parts) == 1:
        return parts[0], None, None
    if len(parts) == 2:
        return parts[1], parts[0], None
    return parts[1], parts[0], " ".join(parts[2:])


def _parse_rating(raw: str | None) -> int | None:
    if not raw:
        return None
    cleaned = raw.strip().replace(",", ".")
    if not cleaned:
        return None
    try:
        val = int(round(float(cleaned)))
    except ValueError:
        return None
    return max(0, min(5, val))


def _normalize_date(raw: str | None) -> str | None:
    if not raw:
        return None
    s = raw.strip()
    if not s:
        return None
    # Strip trailing timezone Z or fractional seconds if ISO
    s_clean = s.rstrip("Z").split(".")[0]
    for fmt in DATE_FORMATS:
        try:
            dt = datetime.strptime(s_clean, fmt)
            return dt.strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
    return s


def _parse_tags(raw: str | None) -> list[str]:
    if not raw:
        return []
    parts = re.split(r"[,;|]+", raw)
    seen: set[str] = set()
    result: list[str] = []
    for p in parts:
        cleaned = p.strip()
        if cleaned and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            result.append(cleaned)
    return result


def _merge_tags(a: list[str], b: list[str]) -> list[str]:
    if not b:
        return a
    if not a:
        return list(b)
    seen = {t.lower() for t in a}
    merged = list(a)
    for t in b:
        if t.lower() not in seen:
            seen.add(t.lower())
            merged.append(t)
    return sorted(merged)


BatchEntry = tuple[
    str,  # email
    str,  # email_domain
    str | None,  # email_status
    str | None,  # email_error
    int | None,  # rating
    list[str],  # tags
    str | None,  # added_at
    str | None,  # first_name
    str | None,  # last_name
    str | None,  # middle_name
    str | None,  # phone
    dict[str, Any],  # extra_fields
]


def _merge_entry(existing: BatchEntry, incoming: BatchEntry, update_mode: str) -> BatchEntry:
    email, domain, st1, err1, rt1, tg1, ad1, fn1, ln1, mn1, ph1, ex1 = existing
    _, _, st2, err2, rt2, tg2, ad2, fn2, ln2, mn2, ph2, ex2 = incoming
    merged_tags = _merge_tags(tg1, tg2)

    if update_mode == "update_changed":
        merged_extra = dict(ex1)
        if ex2:
            merged_extra.update({k: v for k, v in ex2.items() if v})
        return (
            email,
            domain,
            st2 or st1,
            err1 or err2,
            rt2 if rt2 is not None else rt1,
            merged_tags,
            ad1 or ad2,
            fn2 or fn1,
            ln2 or ln1,
            mn2 or mn1,
            ph2 or ph1,
            merged_extra,
        )

    merged_extra = dict(ex1)
    if ex2:
        for k, v in ex2.items():
            if k not in merged_extra or not merged_extra[k]:
                merged_extra[k] = v
    return (
        email,
        domain,
        st1 or st2,
        err1 or err2,
        rt1 if rt1 is not None else rt2,
        merged_tags,
        ad1 or ad2,
        fn1 or fn2,
        ln1 or ln2,
        mn1 or mn2,
        ph1 or ph2,
        merged_extra,
    )


class ImportService:
    def __init__(
        self,
        db: Database,
        storage: FileStorage,
        parsers: ParserRegistry,
        file_repo: FileRepository,
        customer_repo: CustomerRepository,
    ) -> None:
        self.db = db
        self.storage = storage
        self.parsers = parsers
        self.file_repo = file_repo
        self.customer_repo = customer_repo

    def upload_and_inspect(self, original_filename: str, stream: BinaryIO) -> dict[str, Any]:
        parser = self.parsers.get_parser(original_filename)
        stored_path, file_size = self.storage.save_stream(original_filename, stream)
        try:
            inspection = parser.inspect(stored_path, preview_limit=settings.preview_rows_limit)
            file_type = stored_path.suffix.lstrip(".").lower()
            with self.db.session() as conn:
                file_id = self.file_repo.create(
                    conn,
                    original_name=original_filename,
                    stored_path=str(stored_path),
                    file_type=file_type,
                    file_size=file_size,
                    encoding=inspection.encoding,
                    delimiter=inspection.delimiter,
                    headers=inspection.headers,
                    suggested_mapping=inspection.suggested_mapping,
                    total_rows=inspection.estimated_rows,
                )
                record = self.file_repo.get_by_id(conn, file_id)
            return {
                "file": record,
                "preview_rows": inspection.preview_rows,
                "suggested_mapping": inspection.suggested_mapping,
            }
        except Exception:
            self.storage.delete(str(stored_path))
            raise

    def get_file_preview(
        self,
        file_id: int,
        encoding: str | None = None,
        delimiter: str | None = None,
    ) -> dict[str, Any]:
        with self.db.session() as conn:
            record = self.file_repo.get_by_id(conn, file_id)
        if not record:
            raise NotFoundError(f"Файл #{file_id} не найден")
        parser = self.parsers.get_parser(record["original_name"])
        inspection = parser.inspect(
            Path(record["stored_path"]),
            preview_limit=settings.preview_rows_limit,
            encoding=encoding,
            delimiter=delimiter,
        )
        if (
            inspection.encoding != record["encoding"]
            or inspection.delimiter != record["delimiter"]
            or inspection.headers != record["headers"]
        ):
            with self.db.session() as conn:
                self.file_repo.update_inspection(
                    conn,
                    file_id,
                    encoding=inspection.encoding,
                    delimiter=inspection.delimiter,
                    headers=inspection.headers,
                )
                record = self.file_repo.get_by_id(conn, file_id)
            suggested = inspection.suggested_mapping
        else:
            suggested = record["column_mapping"] or inspection.suggested_mapping

        return {
            "file": record,
            "preview_rows": inspection.preview_rows,
            "suggested_mapping": suggested,
        }

    def list_files(self) -> list[dict[str, Any]]:
        with self.db.session() as conn:
            return self.file_repo.list_all(conn)

    def delete_file(self, file_id: int) -> None:
        with self.db.session() as conn:
            record = self.file_repo.get_by_id(conn, file_id)
            if not record:
                raise NotFoundError(f"Файл #{file_id} не найден")
            self.file_repo.delete(conn, file_id)
        self.storage.delete(record["stored_path"])

    def execute_import(
        self,
        file_id: int,
        column_mapping: dict[str, str],
        encoding: str | None = None,
        delimiter: str | None = None,
        update_mode: str = "update_changed",
        default_rating: int | None = None,
        default_tags: list[str] | None = None,
        reset_default_tags: bool = False,
    ) -> ImportSummary:
        with self.db.session() as conn:
            record = self.file_repo.get_by_id(conn, file_id)
        if not record:
            raise NotFoundError(f"Файл #{file_id} не найден")

        headers: list[str] = record["headers"]
        if not headers:
            raise ValidationError("Файл не содержит заголовков колонок")

        clean_default_tags = _merge_tags([], [t.strip() for t in (default_tags or []) if t.strip()])

        email_idx: int | None = None
        email_status_idx: int | None = None
        rating_idx: int | None = None
        tags_idx: int | None = None
        added_at_idx: int | None = None
        first_name_idx: int | None = None
        last_name_idx: int | None = None
        middle_name_idx: int | None = None
        full_name_idx: int | None = None
        phone_idx: int | None = None
        extra_cols: list[tuple[int, str]] = []

        for idx, header in enumerate(headers):
            role = column_mapping.get(header, "ignore")
            if role not in STANDARD_FIELDS:
                raise ValidationError(f"Неизвестная роль колонки '{role}' для '{header}'")
            if role == "email":
                email_idx = idx
            elif role == "email_status":
                email_status_idx = idx
            elif role == "rating":
                rating_idx = idx
            elif role == "tags":
                tags_idx = idx
            elif role == "added_at":
                added_at_idx = idx
            elif role == "first_name":
                first_name_idx = idx
            elif role == "last_name":
                last_name_idx = idx
            elif role == "middle_name":
                middle_name_idx = idx
            elif role == "full_name":
                full_name_idx = idx
            elif role == "phone":
                phone_idx = idx
            elif role == "extra":
                extra_cols.append((idx, header))

        if email_idx is None:
            raise ValidationError("Необходимо указать колонку для электронной почты (email)")

        use_encoding = encoding or record["encoding"]
        use_delimiter = delimiter or record["delimiter"]
        file_path = Path(record["stored_path"])
        parser = self.parsers.get_parser(record["original_name"])

        started_at = time.perf_counter()
        total_rows = 0
        imported_new = 0
        updated_existing = 0
        merged_duplicates = 0
        skipped_rows = 0
        batch_size = settings.import_batch_size

        try:
            with self.db.session() as conn:
                if reset_default_tags and clean_default_tags:
                    self.customer_repo.bulk_update_tags(
                        conn,
                        where_sql="1=1",
                        params=[],
                        add_tags=[],
                        remove_tags=clean_default_tags,
                    )
                self.customer_repo.create_staging_table(conn)
                batch_map: dict[str, BatchEntry] = {}
                intra_batch_dupes = 0

                def flush_batch() -> None:
                    nonlocal imported_new, updated_existing, merged_duplicates, intra_batch_dupes
                    if not batch_map:
                        return
                    serialized = [
                        (
                            item[0],
                            item[1],
                            item[2],
                            item[3],
                            item[4],
                            json.dumps(item[5], ensure_ascii=False) if item[5] else "[]",
                            item[6],
                            item[7],
                            item[8],
                            item[9],
                            item[10],
                            json.dumps(item[11], ensure_ascii=False) if item[11] else "{}",
                        )
                        for item in batch_map.values()
                    ]
                    new_cnt, existing_cnt, upd_cnt = self.customer_repo.upsert_batch(
                        conn, file_id, serialized, update_mode=update_mode
                    )
                    imported_new += new_cnt
                    updated_existing += upd_cnt
                    merged_duplicates += existing_cnt + intra_batch_dupes
                    batch_map.clear()
                    intra_batch_dupes = 0

                for row in parser.iter_rows(file_path, encoding=use_encoding, delimiter=use_delimiter):
                    total_rows += 1
                    row_len = len(row)
                    if email_idx >= row_len:
                        skipped_rows += 1
                        continue

                    raw_email = row[email_idx].strip().lower()
                    if not raw_email or "@" not in raw_email or not EMAIL_CLEAN_RE.match(raw_email):
                        skipped_rows += 1
                        continue

                    domain = raw_email.rsplit("@", 1)[1]
                    email_err = classify_email_error(raw_email, domain)

                    st = (
                        row[email_status_idx].strip() or None
                        if (email_status_idx is not None and email_status_idx < row_len)
                        else None
                    )
                    rt = (
                        _parse_rating(row[rating_idx])
                        if (rating_idx is not None and rating_idx < row_len)
                        else None
                    )
                    if rt is None and default_rating is not None:
                        rt = default_rating

                    row_tags = (
                        _parse_tags(row[tags_idx])
                        if (tags_idx is not None and tags_idx < row_len)
                        else []
                    )
                    tg = _merge_tags(row_tags, clean_default_tags) if clean_default_tags else row_tags

                    ad = (
                        _normalize_date(row[added_at_idx])
                        if (added_at_idx is not None and added_at_idx < row_len)
                        else None
                    )

                    fn = row[first_name_idx].strip() or None if (first_name_idx is not None and first_name_idx < row_len) else None
                    ln = row[last_name_idx].strip() or None if (last_name_idx is not None and last_name_idx < row_len) else None
                    mn = row[middle_name_idx].strip() or None if (middle_name_idx is not None and middle_name_idx < row_len) else None

                    if full_name_idx is not None and full_name_idx < row_len:
                        s_fn, s_ln, s_mn = _split_full_name(row[full_name_idx])
                        fn = fn or s_fn
                        ln = ln or s_ln
                        mn = mn or s_mn

                    ph = row[phone_idx].strip() or None if (phone_idx is not None and phone_idx < row_len) else None

                    extra: dict[str, Any] = {}
                    for col_i, col_name in extra_cols:
                        if col_i < row_len:
                            val = row[col_i].strip()
                            if val:
                                extra[col_name] = val

                    entry: BatchEntry = (raw_email, domain, st, email_err, rt, tg, ad, fn, ln, mn, ph, extra)
                    if raw_email in batch_map:
                        batch_map[raw_email] = _merge_entry(batch_map[raw_email], entry, update_mode)
                        intra_batch_dupes += 1
                    else:
                        batch_map[raw_email] = entry

                    if len(batch_map) >= batch_size:
                        flush_batch()

                flush_batch()
                self.customer_repo.drop_staging_table(conn)

                duration_ms = int((time.perf_counter() - started_at) * 1000)
                self.file_repo.mark_completed(
                    conn,
                    file_id,
                    column_mapping=column_mapping,
                    encoding=use_encoding,
                    delimiter=use_delimiter,
                    total_rows=total_rows,
                    imported_new=imported_new,
                    updated_existing=updated_existing,
                    merged_duplicates=merged_duplicates,
                    skipped_rows=skipped_rows,
                    duration_ms=duration_ms,
                )

            return ImportSummary(
                file_id=file_id,
                total_rows=total_rows,
                imported_new=imported_new,
                updated_existing=updated_existing,
                merged_duplicates=merged_duplicates,
                skipped_rows=skipped_rows,
                duration_ms=duration_ms,
            )
        except Exception as exc:
            with self.db.session() as conn:
                self.file_repo.mark_failed(conn, file_id, str(exc))
            raise
