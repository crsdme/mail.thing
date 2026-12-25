from pathlib import Path
import shutil
import sqlite3
import tempfile
from typing import Any, BinaryIO

from app.core.database import Database
from app.domain.exceptions import ValidationError


class BackupService:
    """Creates consistent SQLite snapshots (without API secrets) and restores them safely."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def create_sanitized_backup(self) -> Path:
        fd, tmp_name = tempfile.mkstemp(prefix="customer_filter_backup_", suffix=".db")
        tmp_path = Path(tmp_name)
        # Close raw fd so sqlite3 can open it cleanly on Windows
        import os

        os.close(fd)

        src = self.db.connect()
        dst = sqlite3.connect(str(tmp_path))
        try:
            src.backup(dst)
            # Strip API keys / secrets from exported backup
            dst.execute("DELETE FROM app_settings WHERE key LIKE 'sendpulse_%'")
            dst.commit()
            dst.execute("VACUUM")
        except Exception:
            dst.close()
            if tmp_path.exists():
                tmp_path.unlink()
            raise
        finally:
            src.close()
            dst.close()

        return tmp_path

    def restore_from_stream(self, stream: BinaryIO) -> dict[str, Any]:
        fd, tmp_name = tempfile.mkstemp(prefix="customer_filter_restore_", suffix=".db")
        tmp_path = Path(tmp_name)
        import os

        os.close(fd)

        try:
            with tmp_path.open("wb") as out:
                shutil.copyfileobj(stream, out, length=1024 * 1024)

            # Validate uploaded SQLite file
            try:
                src = sqlite3.connect(str(tmp_path))
                tables = {
                    r[0]
                    for r in src.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
            except sqlite3.DatabaseError as exc:
                raise ValidationError("Загруженный файл не является корректной базой SQLite (.db)") from exc

            if "customers" not in tables:
                src.close()
                raise ValidationError("В файле бэкапа отсутствует таблица customers")

            # Preserve local SendPulse credentials before overwriting DB
            preserved_secrets: list[tuple[str, str]] = []
            with self.db.session() as conn:
                rows = conn.execute(
                    "SELECT key, value FROM app_settings WHERE key LIKE 'sendpulse_%'"
                ).fetchall()
                preserved_secrets = [(r["key"], r["value"]) for r in rows]

            dst = self.db.connect()
            try:
                src.backup(dst)
                dst.commit()
            finally:
                src.close()
                dst.close()

            # Ensure schema/migrations are up to date and restore local API secrets
            self.db.init_schema()
            with self.db.session() as conn:
                for k, v in preserved_secrets:
                    conn.execute(
                        """
                        INSERT INTO app_settings (key, value, updated_at)
                        VALUES (?, ?, datetime('now'))
                        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now')
                        """,
                        (k, v),
                    )
                customers_cnt = conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
                segments_cnt = conn.execute("SELECT COUNT(*) FROM segments").fetchone()[0]
                books_cnt = conn.execute("SELECT COUNT(*) FROM address_books").fetchone()[0]
                domains_cnt = conn.execute("SELECT COUNT(*) FROM domain_rules").fetchone()[0]

            return {
                "restored": True,
                "customers": customers_cnt,
                "segments": segments_cnt,
                "address_books": books_cnt,
                "domain_rules": domains_cnt,
            }
        finally:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
