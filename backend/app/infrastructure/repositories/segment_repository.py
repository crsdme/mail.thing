import json
import sqlite3
from typing import Any


class SegmentRepository:
    def create(
        self,
        conn: sqlite3.Connection,
        *,
        name: str,
        description: str,
        filter_rules: dict[str, Any],
    ) -> int:
        cur = conn.execute(
            """
            INSERT INTO segments (name, description, filter_rules_json)
            VALUES (?, ?, ?)
            """,
            (name, description, json.dumps(filter_rules, ensure_ascii=False)),
        )
        return int(cur.lastrowid)

    def get_by_id(self, conn: sqlite3.Connection, segment_id: int) -> dict[str, Any] | None:
        row = conn.execute("SELECT * FROM segments WHERE id = ?", (segment_id,)).fetchone()
        return self._row_to_dict(row) if row else None

    def list_all(self, conn: sqlite3.Connection) -> list[dict[str, Any]]:
        rows = conn.execute(
            "SELECT * FROM segments ORDER BY LOWER(name) ASC, id ASC"
        ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def update(
        self,
        conn: sqlite3.Connection,
        segment_id: int,
        *,
        name: str,
        description: str,
        filter_rules: dict[str, Any],
    ) -> bool:
        cur = conn.execute(
            """
            UPDATE segments
            SET name = ?, description = ?, filter_rules_json = ?, updated_at = datetime('now')
            WHERE id = ?
            """,
            (name, description, json.dumps(filter_rules, ensure_ascii=False), segment_id),
        )
        return cur.rowcount > 0

    def delete(self, conn: sqlite3.Connection, segment_id: int) -> bool:
        cur = conn.execute("DELETE FROM segments WHERE id = ?", (segment_id,))
        return cur.rowcount > 0

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        d["filter_rules"] = json.loads(d.pop("filter_rules_json") or '{"match":"AND","conditions":[]}')
        return d
