import csv
from pathlib import Path
import re
from typing import Iterator

from app.domain.models import FileInspectionResult
from app.infrastructure.parsers.base import BaseFileParser


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^[\d\s+\-().]{7,20}$")

# Column name heuristics (RU / UA / EN)
HEADER_PATTERNS: list[tuple[str, tuple[str, ...]]] = [
    ("email_status", ("email_status", "email status", "mail_status", "статус email", "статус почты", "статус пошти")),
    ("email", ("email", "e-mail", "mail", "почта", "пошта", "електрон", "электрон")),
    ("rating", ("rating", "stars", "score", "рейтинг", "звезд", "зірок", "оценка", "оцінка")),
    ("tags", ("tags", "tag", "теги", "тег", "метки", "мітки")),
    ("added_at", ("added_at", "date_added", "added", "created_at", "дата добавления", "дата додавання", "дата регистрации")),
    ("phone", ("phone", "tel", "mobile", "телефон", "тел", "моб", "номер")),
    ("full_name", ("full_name", "fullname", "фио", "ф.и.о", "піб", "п.і.б", "клиент", "клієнт", "pib", "fio")),
    ("last_name", ("last_name", "lastname", "surname", "фамилия", "фамілія", "прізвище", "призвище")),
    ("first_name", ("first_name", "firstname", "name", "имя", "ім'я", "імя")),
    ("middle_name", ("middle_name", "middlename", "patronymic", "отчество", "по батькові", "по-батькові", "батькові", "батьков")),
]


def detect_encoding(sample: bytes) -> str:
    if sample.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"

    # Trim to last newline so we never split a multi-byte UTF-8 character in half
    last_nl = sample.rfind(b"\n")
    if last_nl > 0:
        sample = sample[:last_nl]

    # 1. Exact UTF-8 check
    try:
        sample.decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError:
        pass

    # 2. Tolerant UTF-8 check: if almost all bytes decode cleanly and produce Cyrillic/Unicode
    decoded_utf8 = sample.decode("utf-8", errors="replace")
    replacement_ratio = decoded_utf8.count("\ufffd") / max(1, len(decoded_utf8))
    if replacement_ratio < 0.01:
        return "utf-8"

    # 3. Try Windows-1251 (common for legacy RU/UA CSV exports)
    try:
        sample.decode("cp1251")
        return "cp1251"
    except UnicodeDecodeError:
        pass

    return "utf-8"


def detect_delimiter(sample_text: str) -> str:
    lines = [line for line in sample_text.splitlines() if line.strip()][:20]
    if not lines:
        return ","
    candidates = [",", ";", "\t", "|"]
    best_delim = ","
    best_score = -1.0
    for delim in candidates:
        counts = [line.count(delim) for line in lines]
        if max(counts) == 0:
            continue
        avg = sum(counts) / len(counts)
        consistency = sum(1 for c in counts if c == counts[0]) / len(counts)
        score = avg * (0.5 + consistency)
        if score > best_score:
            best_score = score
            best_delim = delim
    return best_delim


def suggest_mapping(headers: list[str], preview_rows: list[list[str]]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    used_standard: set[str] = set()

    # Pass 1: Match strictly by header names first so e.g. 'phone' wins over numeric 'subscriber_id'
    for raw_header in headers:
        normalized = raw_header.strip().lower()
        assigned: str | None = None

        for target, keywords in HEADER_PATTERNS:
            if target in used_standard:
                continue
            if any(kw in normalized for kw in keywords):
                # Avoid matching 'phone_status' or 'email_status' as primary phone/email
                if target in ("email", "phone") and ("status" in normalized or "статус" in normalized):
                    continue
                assigned = target
                break

        if assigned:
            used_standard.add(assigned)
            mapping[raw_header] = assigned

    # Pass 2: Fallback value-based detection for still-unassigned email / phone
    for idx, raw_header in enumerate(headers):
        if raw_header in mapping:
            continue
        normalized = raw_header.strip().lower()
        assigned: str | None = None

        if preview_rows:
            values = [row[idx].strip() for row in preview_rows if idx < len(row) and row[idx].strip()]
            if values:
                if "email" not in used_standard and sum(1 for v in values if EMAIL_RE.match(v)) >= max(1, len(values) // 2):
                    assigned = "email"
                elif (
                    "phone" not in used_standard
                    and "id" not in normalized
                    and sum(1 for v in values if PHONE_RE.match(v) and sum(ch.isdigit() for ch in v) >= 7) >= max(1, len(values) // 2)
                ):
                    assigned = "phone"

        if assigned:
            used_standard.add(assigned)
            mapping[raw_header] = assigned
        else:
            mapping[raw_header] = "extra"

    return mapping


def estimate_line_count(file_path: Path) -> int:
    count = 0
    with file_path.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            count += chunk.count(b"\n")
    return max(0, count - 1)


class CsvFileParser(BaseFileParser):
    supported_extensions = (".csv", ".txt")

    def inspect(
        self,
        file_path: Path,
        preview_limit: int = 10,
        encoding: str | None = None,
        delimiter: str | None = None,
    ) -> FileInspectionResult:
        with file_path.open("rb") as f:
            sample_bytes = f.read(65_536)

        resolved_encoding = encoding or detect_encoding(sample_bytes)
        sample_text = sample_bytes.decode(resolved_encoding, errors="replace")
        resolved_delimiter = delimiter or detect_delimiter(sample_text)

        headers: list[str] = []
        preview_rows: list[list[str]] = []

        with file_path.open("r", encoding=resolved_encoding, errors="replace", newline="") as f:
            reader = csv.reader(f, delimiter=resolved_delimiter)
            try:
                raw_headers = next(reader)
            except StopIteration:
                raw_headers = []

            # Ensure unique non-empty header names
            seen: dict[str, int] = {}
            for i, col in enumerate(raw_headers):
                clean = col.strip() or f"column_{i + 1}"
                if clean in seen:
                    seen[clean] += 1
                    clean = f"{clean}_{seen[clean]}"
                else:
                    seen[clean] = 1
                headers.append(clean)

            for _ in range(preview_limit):
                try:
                    row = next(reader)
                except StopIteration:
                    break
                if any(cell.strip() for cell in row):
                    preview_rows.append(row[: len(headers)] + [""] * max(0, len(headers) - len(row)))

        mapping = suggest_mapping(headers, preview_rows)
        estimated_rows = estimate_line_count(file_path)

        return FileInspectionResult(
            headers=headers,
            preview_rows=preview_rows,
            encoding=resolved_encoding,
            delimiter=resolved_delimiter,
            suggested_mapping=mapping,
            estimated_rows=estimated_rows,
        )

    def iter_rows(
        self,
        file_path: Path,
        encoding: str = "utf-8",
        delimiter: str = ",",
    ) -> Iterator[list[str]]:
        with file_path.open("r", encoding=encoding, errors="replace", newline="") as f:
            reader = csv.reader(f, delimiter=delimiter)
            try:
                next(reader)  # skip header
            except StopIteration:
                return
            for row in reader:
                yield row
