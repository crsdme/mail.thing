from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
import json
import threading
import time
from typing import Any
import uuid

from app.core.database import Database
from app.domain.email_validator import classify_email_error
from app.domain.exceptions import AppError, NotFoundError
from app.infrastructure.integrations.sendpulse_client import SendPulseClient
from app.infrastructure.repositories.address_book_repository import AddressBookRepository
from app.infrastructure.repositories.customer_repository import CustomerRepository
from app.infrastructure.repositories.settings_repository import SettingsRepository
from app.services.filter_builder import FilterBuilder
from app.services.import_service import EMAIL_CLEAN_RE, _merge_tags, _normalize_date


KEY_CLIENT_ID = "sendpulse_client_id"
KEY_CLIENT_SECRET = "sendpulse_client_secret"


def _mask_secret(secret: str | None) -> str:
    if not secret:
        return ""
    if len(secret) <= 6:
        return "*" * len(secret)
    return secret[:3] + "*" * (len(secret) - 6) + secret[-3:]


@dataclass
class SendPulseJob:
    job_id: str
    job_type: str  # "sync" | "push"
    status: str = "running"  # "running" | "completed" | "failed" | "cancelled"
    processed: int = 0
    total: int = 0
    imported_new: int = 0
    updated_existing: int = 0
    merged_duplicates: int = 0
    skipped_rows: int = 0
    sent_count: int = 0
    remote_book_id: int | None = None
    error: str | None = None
    started_at: float = field(default_factory=time.perf_counter)
    finished_at: float | None = None
    cancel_requested: bool = False
    logs: list[str] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def log(self, message: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        with self._lock:
            self.logs.append(f"[{ts}] {message}")
            if len(self.logs) > 200:
                self.logs = self.logs[-200:]

    def to_dict(self) -> dict[str, Any]:
        with self._lock:
            elapsed = (self.finished_at or time.perf_counter()) - self.started_at
            return {
                "job_id": self.job_id,
                "job_type": self.job_type,
                "status": self.status,
                "processed": self.processed,
                "total": self.total,
                "imported_new": self.imported_new,
                "updated_existing": self.updated_existing,
                "merged_duplicates": self.merged_duplicates,
                "skipped_rows": self.skipped_rows,
                "sent_count": self.sent_count,
                "remote_book_id": self.remote_book_id,
                "error": self.error,
                "elapsed_ms": int(elapsed * 1000),
                "logs": list(self.logs),
            }


class SendPulseService:
    def __init__(
        self,
        db: Database,
        settings_repo: SettingsRepository,
        customer_repo: CustomerRepository,
        book_repo: AddressBookRepository,
        filter_builder: FilterBuilder,
    ) -> None:
        self.db = db
        self.settings_repo = settings_repo
        self.customer_repo = customer_repo
        self.book_repo = book_repo
        self.filter_builder = filter_builder
        self._jobs: dict[str, SendPulseJob] = {}
        self._latest_job_id: str | None = None
        self._jobs_lock = threading.Lock()

    def get_config(self) -> dict[str, Any]:
        with self.db.session() as conn:
            cid = self.settings_repo.get(conn, KEY_CLIENT_ID) or ""
            csec = self.settings_repo.get(conn, KEY_CLIENT_SECRET) or ""
        return {
            "configured": bool(cid and csec),
            "client_id": cid,
            "client_secret_masked": _mask_secret(csec),
        }

    def save_config(self, client_id: str, client_secret: str) -> dict[str, Any]:
        cid = client_id.strip()
        csec = client_secret.strip()
        with SendPulseClient(cid, csec) as client:
            client.authenticate()

        with self.db.session() as conn:
            self.settings_repo.set(conn, KEY_CLIENT_ID, cid)
            self.settings_repo.set(conn, KEY_CLIENT_SECRET, csec)

        return {
            "configured": True,
            "client_id": cid,
            "client_secret_masked": _mask_secret(csec),
        }

    def _get_credentials(self) -> tuple[str, str]:
        with self.db.session() as conn:
            cid = self.settings_repo.get(conn, KEY_CLIENT_ID)
            csec = self.settings_repo.get(conn, KEY_CLIENT_SECRET)
        if not cid or not csec:
            raise AppError(
                "Сначала сохраните Client ID и Client Secret в настройках SendPulse",
                status_code=400,
            )
        return cid, csec

    def _create_client(self) -> SendPulseClient:
        cid, csec = self._get_credentials()
        return SendPulseClient(cid, csec)

    def list_remote_books(self) -> list[dict[str, Any]]:
        with self._create_client() as client:
            raw_books = client.list_address_books()
        return [
            {
                "id": b.get("id"),
                "name": b.get("name", ""),
                "all_email_qty": b.get("all_email_qty", 0),
                "active_email_qty": b.get("active_email_qty", 0),
                "inactive_email_qty": b.get("inactive_email_qty", 0),
                "creationdate": b.get("creationdate", ""),
                "status_explain": b.get("status_explain", ""),
            }
            for b in raw_books
        ]

    def get_job(self, job_id: str) -> dict[str, Any]:
        with self._jobs_lock:
            job = self._jobs.get(job_id)
        if not job:
            raise NotFoundError(f"Задача #{job_id} не найдена")
        return job.to_dict()

    def get_latest_job(self) -> dict[str, Any] | None:
        with self._jobs_lock:
            if not self._latest_job_id:
                return None
            job = self._jobs.get(self._latest_job_id)
        return job.to_dict() if job else None

    def cancel_job(self, job_id: str) -> dict[str, Any]:
        with self._jobs_lock:
            job = self._jobs.get(job_id)
        if not job:
            raise NotFoundError(f"Задача #{job_id} не найдена")
        job.cancel_requested = True
        job.log("Запрошена отмена задачи пользователем...")
        return job.to_dict()

    def start_sync_job(
        self,
        *,
        remote_book_id: int,
        update_mode: str = "update_changed",
        default_tags: list[str] | None = None,
        reset_default_tags: bool = False,
    ) -> dict[str, Any]:
        cid, csec = self._get_credentials()
        job = SendPulseJob(
            job_id=uuid.uuid4().hex[:12],
            job_type="sync",
            remote_book_id=remote_book_id,
        )
        job.log(f"Старт синхронизации из SendPulse (книга #{remote_book_id})...")
        with self._jobs_lock:
            for existing in self._jobs.values():
                if existing.status == "running":
                    raise AppError(
                        "Другая задача SendPulse уже выполняется. Дождитесь завершения или нажмите «Остановить».",
                        status_code=409,
                    )
            self._jobs[job.job_id] = job
            self._latest_job_id = job.job_id

        thread = threading.Thread(
            target=self._run_sync_job,
            kwargs={
                "job": job,
                "cid": cid,
                "csec": csec,
                "remote_book_id": remote_book_id,
                "update_mode": update_mode,
                "default_tags": default_tags or [],
                "reset_default_tags": reset_default_tags,
            },
            daemon=True,
        )
        thread.start()
        return job.to_dict()

    def _run_sync_job(
        self,
        *,
        job: SendPulseJob,
        cid: str,
        csec: str,
        remote_book_id: int,
        update_mode: str,
        default_tags: list[str],
        reset_default_tags: bool,
    ) -> None:
        clean_tags = _merge_tags([], [t.strip() for t in default_tags if t.strip()])
        tags_json = json.dumps(clean_tags, ensure_ascii=False) if clean_tags else "[]"

        try:
            with SendPulseClient(cid, csec) as client:
                job.log("Авторизация в SendPulse API...")
                client.authenticate()
                book_info = client.get_book_info(remote_book_id)
                total_qty = int(book_info.get("all_email_qty") or 0)
                book_name = book_info.get("name") or f"#{remote_book_id}"
                job.total = total_qty
                job.log(
                    f"Книга «{book_name}»: всего контактов в SendPulse — {total_qty:,}".replace(",", " ")
                )

                if reset_default_tags and clean_tags:
                    with self.db.session() as conn:
                        self.customer_repo.bulk_update_tags(
                            conn,
                            where_sql="1=1",
                            params=[],
                            add_tags=[],
                            remove_tags=clean_tags,
                        )
                    job.log(f"Сброшены теги {', '.join(clean_tags)} у существующей базы")

                page_size = 100
                batch_map: dict[str, tuple[Any, ...]] = {}

                def flush_to_db() -> None:
                    if not batch_map:
                        return
                    with self.db.session() as conn:
                        self.customer_repo.create_staging_table(conn)
                        new_cnt, existing_cnt, upd_cnt = self.customer_repo.upsert_batch(
                            conn, None, list(batch_map.values()), update_mode=update_mode
                        )
                        self.customer_repo.drop_staging_table(conn)
                    job.imported_new += new_cnt
                    job.updated_existing += upd_cnt
                    job.merged_duplicates += existing_cnt
                    batch_map.clear()
                    job.log(
                        f"Сохранено в SQLite: обработано {job.processed:,} / {job.total:,} "
                        f"(новых: {job.imported_new:,}, обновлено: {job.updated_existing:,})".replace(",", " ")
                    )

                def process_contacts(contacts: list[dict[str, Any]]) -> None:
                    for contact in contacts:
                        job.processed += 1
                        raw_email = str(contact.get("email") or "").strip().lower()
                        if not raw_email or "@" not in raw_email or not EMAIL_CLEAN_RE.match(raw_email):
                            job.skipped_rows += 1
                            continue

                        domain = raw_email.rsplit("@", 1)[1]
                        status = str(contact.get("status_explain") or "").strip() or None
                        added_at = _normalize_date(contact.get("add_date"))
                        phone = str(contact.get("phone") or "").strip() or None

                        variables = contact.get("variables") or {}
                        if not isinstance(variables, dict):
                            variables = {}

                        first_name: str | None = None
                        last_name: str | None = None
                        middle_name: str | None = None
                        extra: dict[str, Any] = {}

                        for k, v in variables.items():
                            val = str(v).strip() if v is not None else ""
                            if not val:
                                continue
                            kl = k.strip().lower()
                            if kl in ("name", "first_name", "firstname", "имя", "ім'я") and not first_name:
                                first_name = val
                            elif kl in ("lastname", "last_name", "surname", "фамилия", "прізвище") and not last_name:
                                last_name = val
                            elif kl in ("middle_name", "patronymic", "отчество", "по батькові") and not middle_name:
                                middle_name = val
                            elif kl in ("phone", "телефон") and not phone:
                                phone = val
                            else:
                                extra[k] = val

                        batch_map[raw_email] = (
                            raw_email,
                            domain,
                            status,
                            classify_email_error(raw_email, domain),
                            None,
                            tags_json,
                            added_at,
                            first_name,
                            last_name,
                            middle_name,
                            phone,
                            json.dumps(extra, ensure_ascii=False) if extra else "{}",
                        )

                # Fetch pages in parallel waves (5 workers) for ~5x speedup
                wave_workers = 5
                offset = 0
                done = False
                last_log_processed = 0

                with ThreadPoolExecutor(max_workers=wave_workers) as pool:
                    while not done:
                        if job.cancel_requested:
                            flush_to_db()
                            job.status = "cancelled"
                            job.finished_at = time.perf_counter()
                            job.log("Синхронизация остановлена пользователем.")
                            return

                        offsets = [offset + i * page_size for i in range(wave_workers)]
                        futures = [
                            pool.submit(client.fetch_book_emails_page, remote_book_id, off, page_size)
                            for off in offsets
                        ]

                        for fut in futures:
                            page = fut.result()
                            if not page:
                                done = True
                                continue
                            process_contacts(page)
                            if len(page) < page_size:
                                done = True

                        offset += wave_workers * page_size

                        if len(batch_map) >= 2000:
                            flush_to_db()
                            last_log_processed = job.processed
                        elif job.processed - last_log_processed >= 500:
                            job.log(
                                f"Загружено из API: {job.processed:,} / {job.total or '?'} контактов...".replace(",", " ")
                            )
                            last_log_processed = job.processed

                flush_to_db()
                job.status = "completed"
                job.finished_at = time.perf_counter()
                elapsed_s = job.finished_at - job.started_at
                job.log(
                    f"Готово за {elapsed_s:.1f} сек! Всего: {job.processed:,}, "
                    f"новых: {job.imported_new:,}, обновлено: {job.updated_existing:,}, "
                    f"пропущено: {job.skipped_rows:,}.".replace(",", " ")
                )
        except Exception as exc:
            job.status = "failed"
            job.error = str(exc)
            job.finished_at = time.perf_counter()
            job.log(f"ОШИБКА: {exc}")

    def start_push_job(
        self,
        *,
        local_book_id: int,
        remote_book_id: int | None = None,
        remote_book_name: str | None = None,
    ) -> dict[str, Any]:
        cid, csec = self._get_credentials()
        with self.db.session() as conn:
            local_book = self.book_repo.get_by_id(conn, local_book_id)
        if not local_book:
            raise NotFoundError(f"Локальная адресная книга #{local_book_id} не найдена")

        job = SendPulseJob(
            job_id=uuid.uuid4().hex[:12],
            job_type="push",
            total=int(local_book["customers_count"]),
            remote_book_id=remote_book_id,
        )
        job.log(
            f"Старт выгрузки книги «{local_book['name']}» ({job.total:,} конт.) в SendPulse...".replace(",", " ")
        )
        with self._jobs_lock:
            for existing in self._jobs.values():
                if existing.status == "running":
                    raise AppError(
                        "Другая задача SendPulse уже выполняется. Дождитесь завершения или нажмите «Остановить».",
                        status_code=409,
                    )
            self._jobs[job.job_id] = job
            self._latest_job_id = job.job_id

        thread = threading.Thread(
            target=self._run_push_job,
            kwargs={
                "job": job,
                "cid": cid,
                "csec": csec,
                "local_book": local_book,
                "remote_book_id": remote_book_id,
                "remote_book_name": remote_book_name,
            },
            daemon=True,
        )
        thread.start()
        return job.to_dict()

    def _run_push_job(
        self,
        *,
        job: SendPulseJob,
        cid: str,
        csec: str,
        local_book: dict[str, Any],
        remote_book_id: int | None,
        remote_book_name: str | None,
    ) -> None:
        try:
            where_sql, params = self.filter_builder.build(address_book_id=local_book["id"])
            with SendPulseClient(cid, csec) as client:
                job.log("Авторизация в SendPulse API...")
                client.authenticate()

                target_remote_id = remote_book_id
                if target_remote_id is None:
                    name = (remote_book_name or local_book["name"]).strip()
                    job.log(f"Создаём новую книгу «{name}» в SendPulse...")
                    target_remote_id = client.create_address_book(name)
                    job.log(f"Создана книга в SendPulse: ID #{target_remote_id}")
                job.remote_book_id = target_remote_id

                conn = self.db.connect()
                try:
                    batch: list[dict[str, Any]] = []
                    for row in self.customer_repo.iter_filtered_for_export(conn, where_sql, params):
                        if job.cancel_requested:
                            job.status = "cancelled"
                            job.finished_at = time.perf_counter()
                            job.log("Выгрузка остановлена пользователем.")
                            return

                        variables: dict[str, Any] = {}
                        if row["first_name"]:
                            variables["name"] = row["first_name"]
                        if row["last_name"]:
                            variables["Lastname"] = row["last_name"]
                        if row["middle_name"]:
                            variables["middle_name"] = row["middle_name"]
                        if row["phone"]:
                            variables["phone"] = row["phone"]
                        if row["rating"] != "":
                            variables["rating"] = row["rating"]
                        if row["tags"]:
                            variables["tags"] = row["tags"]

                        item: dict[str, Any] = {"email": row["email"]}
                        if variables:
                            item["variables"] = variables
                        batch.append(item)

                        if len(batch) >= 100:
                            client.add_emails_to_book(target_remote_id, batch)
                            job.sent_count += len(batch)
                            job.processed = job.sent_count
                            batch.clear()
                            time.sleep(0.12)
                            if job.sent_count % 500 == 0 or job.sent_count == job.total:
                                job.log(
                                    f"Отправлено в SendPulse: {job.sent_count:,} / {job.total:,}...".replace(",", " ")
                                )

                    if batch:
                        client.add_emails_to_book(target_remote_id, batch)
                        job.sent_count += len(batch)
                        job.processed = job.sent_count
                finally:
                    conn.close()

            job.status = "completed"
            job.finished_at = time.perf_counter()
            elapsed_s = job.finished_at - job.started_at
            job.log(
                f"Выгрузка завершена за {elapsed_s:.1f} сек! Отправлено {job.sent_count:,} контактов в книгу #{job.remote_book_id}.".replace(",", " ")
            )
        except Exception as exc:
            job.status = "failed"
            job.error = str(exc)
            job.finished_at = time.perf_counter()
            job.log(f"ОШИБКА: {exc}")
