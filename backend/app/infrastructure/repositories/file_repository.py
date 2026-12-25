import json
import sqlite3
from typing import Any


class FileRepository:
    def create(
        self,
        conn: sqlite3.Connection,
        *,
        original_name: str,
        stored_path: str,
        file_type: str,
        file_size: int,
        encoding: str,
        delimiter: str,
        headers: list[str],
        suggested_mapping: dict[str, str],
        total_rows: int,
    ) -> int:
        cur = conn.execute(
            """
            INSERT INTO source_files (
                original_name, stored_path, file_type, file_size,
                encoding, delimiter, headers_json, column_mapping_json,
                status, total_rows
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'uploaded', ?)
            """,
            (
                original_name,
                stored_path,
                file_type,
                file_size,
                encoding,
                delimiter,
                json.dumps(headers, ensure_ascii=False),
                json.dumps(suggested_mapping, ensure_ascii=False),
                total_rows,
            ),
        )
        return int(cur.lastrowid)

    def get_by_id(self, conn: sqlite3.Connection, file_id: int) -> dict[str, Any] | None:
        row = conn.execute(
            """
            SELECT sf.*,
                   (SELECT COUNT(*) FROM customer_files cf WHERE cf.file_id = sf.id) AS linked_customers
            FROM source_files sf
            WHERE sf.id = ?
            """,
            (file_id,),
        ).fetchone()
        return self._row_to_dict(row) if row else None

    def list_all(self, conn: sqlite3.Connection) -> list[dict[str, Any]]:
        rows = conn.execute(
            """
            SELECT sf.*,
                   (SELECT COUNT(*) FROM customer_files cf WHERE cf.file_id = sf.id) AS linked_customers
            FROM source_files sf
            ORDER BY sf.created_at DESC, sf.id DESC
            """
        ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def mark_completed(
        self,
        conn: sqlite3.Connection,
        file_id: int,
        *,
        column_mapping: dict[str, str],
        encoding: str,
        delimiter: str,
        total_rows: int,
        imported_new: int,
        updated_existing: int,
        merged_duplicates: int,
        skipped_rows: int,
        duration_ms: int,
    ) -> None:
        conn.execute(
            """
            UPDATE source_files
            SET column_mapping_json = ?,
                encoding = ?,
                delimiter = ?,
                status = 'completed',
                total_rows = ?,
                imported_new = ?,
                updated_existing = ?,
                merged_duplicates = ?,
                skipped_rows = ?,
                duration_ms = ?,
                error_message = NULL,
                imported_at = datetime('now')
            WHERE id = ?
            """,
            (
                json.dumps(column_mapping, ensure_ascii=False),
                encoding,
                delimiter,
                total_rows,
                imported_new,
                updated_existing,
                merged_duplicates,
                skipped_rows,
                duration_ms,
                file_id,
            ),
        )

    def update_inspection(
        self,
        conn: sqlite3.Connection,
        file_id: int,
        *,
        encoding: str,
        delimiter: str,
        headers: list[str],
    ) -> None:
        conn.execute(
            """
            UPDATE source_files
            SET encoding = ?, delimiter = ?, headers_json = ?
            WHERE id = ?
            """,
            (encoding, delimiter, json.dumps(headers, ensure_ascii=False), file_id),
        )

    def mark_failed(self, conn: sqlite3.Connection, file_id: int, error_message: str) -> None:
        conn.execute(
            "UPDATE source_files SET status = 'failed', error_message = ? WHERE id = ?",
            (error_message, file_id),
        )

    def delete(self, conn: sqlite3.Connection, file_id: int) -> bool:
        cur = conn.execute("DELETE FROM source_files WHERE id = ?", (file_id,))
        return cur.rowcount > 0

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        d["headers"] = json.loads(d.pop("headers_json") or "[]")
        raw_mapping = d.pop("column_mapping_json")
        d["column_mapping"] = json.loads(raw_mapping) if raw_mapping else {}
        return d
