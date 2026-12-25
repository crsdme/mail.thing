from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Iterator


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS source_files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    original_name TEXT NOT NULL,
    stored_path TEXT NOT NULL,
    file_type TEXT NOT NULL,
    file_size INTEGER NOT NULL,
    encoding TEXT NOT NULL DEFAULT 'utf-8',
    delimiter TEXT NOT NULL DEFAULT ',',
    headers_json TEXT NOT NULL DEFAULT '[]',
    column_mapping_json TEXT,
    status TEXT NOT NULL DEFAULT 'uploaded',
    total_rows INTEGER NOT NULL DEFAULT 0,
    imported_new INTEGER NOT NULL DEFAULT 0,
    updated_existing INTEGER NOT NULL DEFAULT 0,
    merged_duplicates INTEGER NOT NULL DEFAULT 0,
    skipped_rows INTEGER NOT NULL DEFAULT 0,
    duration_ms INTEGER NOT NULL DEFAULT 0,
    error_message TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    imported_at TEXT
);

CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    email_domain TEXT NOT NULL,
    email_status TEXT,
    email_error TEXT,
    rating INTEGER CHECK (rating IS NULL OR (rating >= 0 AND rating <= 5)),
    tags TEXT NOT NULL DEFAULT '[]',
    added_at TEXT,
    first_name TEXT,
    last_name TEXT,
    middle_name TEXT,
    phone TEXT,
    extra_fields TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_customers_email_domain ON customers(email_domain);
CREATE INDEX IF NOT EXISTS idx_customers_phone ON customers(phone);
CREATE INDEX IF NOT EXISTS idx_customers_last_name ON customers(last_name);
CREATE INDEX IF NOT EXISTS idx_customers_created_at ON customers(created_at DESC);

CREATE TABLE IF NOT EXISTS customer_files (
    customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    file_id INTEGER NOT NULL REFERENCES source_files(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (customer_id, file_id)
);

CREATE INDEX IF NOT EXISTS idx_customer_files_file_id ON customer_files(file_id);

CREATE TABLE IF NOT EXISTS segments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    filter_rules_json TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS address_books (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS address_book_customers (
    address_book_id INTEGER NOT NULL REFERENCES address_books(id) ON DELETE CASCADE,
    customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    added_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (address_book_id, customer_id)
);

CREATE INDEX IF NOT EXISTS idx_abc_customer_id ON address_book_customers(customer_id);

CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS domain_rules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pattern TEXT NOT NULL UNIQUE,
    rule_type TEXT NOT NULL CHECK (rule_type IN ('allow', 'block')),
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


class Database:
    """Thin SQLite connection manager configured for high-throughput bulk operations."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 30000;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.execute("PRAGMA temp_store = MEMORY;")
        conn.execute("PRAGMA cache_size = -64000;")
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def init_schema(self) -> None:
        with self.session() as conn:
            conn.execute("PRAGMA journal_mode = WAL;")
            conn.executescript(SCHEMA_SQL)
            self._migrate_existing_tables(conn)

    @staticmethod
    def _migrate_existing_tables(conn: sqlite3.Connection) -> None:
        customer_cols = {
            row["name"] for row in conn.execute("PRAGMA table_info(customers)").fetchall()
        }
        if "email_status" not in customer_cols:
            conn.execute("ALTER TABLE customers ADD COLUMN email_status TEXT")
        if "email_error" not in customer_cols:
            conn.execute("ALTER TABLE customers ADD COLUMN email_error TEXT")
            from app.domain.email_validator import classify_email_error

            rows = conn.execute("SELECT id, email, email_domain FROM customers").fetchall()
            updates = []
            for r in rows:
                err = classify_email_error(r["email"], r["email_domain"])
                if err:
                    updates.append((err, r["id"]))
            if updates:
                conn.executemany(
                    "UPDATE customers SET email_error = ? WHERE id = ?", updates
                )
        if "rating" not in customer_cols:
            conn.execute("ALTER TABLE customers ADD COLUMN rating INTEGER")
        if "tags" not in customer_cols:
            conn.execute("ALTER TABLE customers ADD COLUMN tags TEXT NOT NULL DEFAULT '[]'")
        if "added_at" not in customer_cols:
            conn.execute("ALTER TABLE customers ADD COLUMN added_at TEXT")
            conn.execute("UPDATE customers SET added_at = created_at WHERE added_at IS NULL")

        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_customers_email_status ON customers(LOWER(email_status))"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_customers_email_error ON customers(email_error)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_customers_rating ON customers(rating)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_customers_added_at ON customers(added_at)"
        )

        file_cols = {
            row["name"] for row in conn.execute("PRAGMA table_info(source_files)").fetchall()
        }
        if "updated_existing" not in file_cols:
            conn.execute(
                "ALTER TABLE source_files ADD COLUMN updated_existing INTEGER NOT NULL DEFAULT 0"
            )

    @contextmanager
    def session(self) -> Iterator[sqlite3.Connection]:
        conn = self.connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
