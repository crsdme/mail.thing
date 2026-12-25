import json
import sqlite3
from typing import Any, Iterator


ALLOWED_SORT_COLUMNS = {
    "id": "c.id",
    "email": "c.email",
    "email_domain": "c.email_domain",
    "email_status": "c.email_status",
    "rating": "c.rating",
    "added_at": "c.added_at",
    "first_name": "c.first_name",
    "last_name": "c.last_name",
    "phone": "c.phone",
    "created_at": "c.created_at",
    "updated_at": "c.updated_at",
}


class CustomerRepository:
    def create_staging_table(self, conn: sqlite3.Connection) -> None:
        conn.execute(
            """
            CREATE TEMP TABLE IF NOT EXISTS _import_stage (
                email TEXT PRIMARY KEY,
                email_domain TEXT NOT NULL,
                email_status TEXT,
                email_error TEXT,
                rating INTEGER,
                tags TEXT NOT NULL,
                added_at TEXT,
                first_name TEXT,
                last_name TEXT,
                middle_name TEXT,
                phone TEXT,
                extra_fields TEXT NOT NULL
            )
            """
        )

    def upsert_batch(
        self,
        conn: sqlite3.Connection,
        file_id: int | None,
        rows: list[
            tuple[
                str,
                str,
                str | None,
                str | None,
                int | None,
                str,
                str | None,
                str | None,
                str | None,
                str | None,
                str | None,
                str,
            ]
        ],
        update_mode: str = "update_changed",
    ) -> tuple[int, int, int]:
        """Bulk upsert deduplicated batch via TEMP table.

        Returns (new_count, existing_count, updated_count).
        """
        if not rows:
            return 0, 0, 0

        conn.execute("DELETE FROM _import_stage")
        conn.executemany(
            """
            INSERT INTO _import_stage (
                email, email_domain, email_status, email_error, rating, tags, added_at,
                first_name, last_name, middle_name, phone, extra_fields
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )

        existing_count = conn.execute(
            "SELECT COUNT(*) FROM _import_stage s INNER JOIN customers c ON c.email = s.email"
        ).fetchone()[0]
        new_count = len(rows) - existing_count

        tags_merge_sql = """
            CASE
                WHEN excluded.tags = '[]' THEN customers.tags
                WHEN customers.tags = '[]' THEN excluded.tags
                ELSE COALESCE((
                    SELECT json_group_array(val)
                    FROM (
                        SELECT value AS val FROM json_each(customers.tags)
                        UNION
                        SELECT value AS val FROM json_each(excluded.tags)
                        ORDER BY val
                    )
                ), '[]')
            END
        """

        tags_changed_cond = """
            (s.tags != '[]' AND EXISTS (
                SELECT 1 FROM json_each(s.tags) ns
                WHERE NOT EXISTS (
                    SELECT 1 FROM json_each(c.tags) cs WHERE LOWER(cs.value) = LOWER(ns.value)
                )
            ))
        """

        if update_mode == "update_changed":
            updated_count = conn.execute(
                f"""
                SELECT COUNT(*)
                FROM _import_stage s
                INNER JOIN customers c ON c.email = s.email
                WHERE (s.email_status IS NOT NULL AND s.email_status != '' AND COALESCE(c.email_status, '') != s.email_status)
                   OR (s.rating IS NOT NULL AND (c.rating IS NULL OR c.rating != s.rating))
                   OR {tags_changed_cond}
                   OR (s.first_name IS NOT NULL AND s.first_name != '' AND COALESCE(c.first_name, '') != s.first_name)
                   OR (s.last_name IS NOT NULL AND s.last_name != '' AND COALESCE(c.last_name, '') != s.last_name)
                   OR (s.middle_name IS NOT NULL AND s.middle_name != '' AND COALESCE(c.middle_name, '') != s.middle_name)
                   OR (s.phone IS NOT NULL AND s.phone != '' AND COALESCE(c.phone, '') != s.phone)
                   OR (s.extra_fields != '{{}}' AND json_patch(c.extra_fields, s.extra_fields) != c.extra_fields)
                """
            ).fetchone()[0]

            conn.execute(
                f"""
                INSERT INTO customers (
                    email, email_domain, email_status, email_error, rating, tags, added_at,
                    first_name, last_name, middle_name, phone, extra_fields
                )
                SELECT email, email_domain, email_status, email_error, rating, tags,
                       COALESCE(NULLIF(added_at, ''), datetime('now')),
                       first_name, last_name, middle_name, phone, extra_fields
                FROM _import_stage
                WHERE 1=1
                ON CONFLICT(email) DO UPDATE SET
                    email_status = COALESCE(NULLIF(excluded.email_status, ''), customers.email_status),
                    email_error = excluded.email_error,
                    rating = COALESCE(excluded.rating, customers.rating),
                    tags = {tags_merge_sql},
                    added_at = COALESCE(NULLIF(customers.added_at, ''), excluded.added_at),
                    first_name = COALESCE(NULLIF(excluded.first_name, ''), customers.first_name),
                    last_name = COALESCE(NULLIF(excluded.last_name, ''), customers.last_name),
                    middle_name = COALESCE(NULLIF(excluded.middle_name, ''), customers.middle_name),
                    phone = COALESCE(NULLIF(excluded.phone, ''), customers.phone),
                    extra_fields = CASE
                        WHEN excluded.extra_fields = '{{}}' THEN customers.extra_fields
                        WHEN customers.extra_fields = '{{}}' THEN excluded.extra_fields
                        ELSE json_patch(customers.extra_fields, excluded.extra_fields)
                    END,
                    updated_at = datetime('now')
                """
            )
        else:
            updated_count = conn.execute(
                f"""
                SELECT COUNT(*)
                FROM _import_stage s
                INNER JOIN customers c ON c.email = s.email
                WHERE ((c.email_status IS NULL OR c.email_status = '') AND s.email_status IS NOT NULL AND s.email_status != '')
                   OR (c.rating IS NULL AND s.rating IS NOT NULL)
                   OR {tags_changed_cond}
                   OR ((c.first_name IS NULL OR c.first_name = '') AND s.first_name IS NOT NULL AND s.first_name != '')
                   OR ((c.last_name IS NULL OR c.last_name = '') AND s.last_name IS NOT NULL AND s.last_name != '')
                   OR ((c.middle_name IS NULL OR c.middle_name = '') AND s.middle_name IS NOT NULL AND s.middle_name != '')
                   OR ((c.phone IS NULL OR c.phone = '') AND s.phone IS NOT NULL AND s.phone != '')
                   OR (s.extra_fields != '{{}}' AND json_patch(s.extra_fields, c.extra_fields) != c.extra_fields)
                """
            ).fetchone()[0]

            conn.execute(
                f"""
                INSERT INTO customers (
                    email, email_domain, email_status, email_error, rating, tags, added_at,
                    first_name, last_name, middle_name, phone, extra_fields
                )
                SELECT email, email_domain, email_status, email_error, rating, tags,
                       COALESCE(NULLIF(added_at, ''), datetime('now')),
                       first_name, last_name, middle_name, phone, extra_fields
                FROM _import_stage
                WHERE 1=1
                ON CONFLICT(email) DO UPDATE SET
                    email_status = COALESCE(NULLIF(customers.email_status, ''), NULLIF(excluded.email_status, '')),
                    email_error = excluded.email_error,
                    rating = COALESCE(customers.rating, excluded.rating),
                    tags = {tags_merge_sql},
                    added_at = COALESCE(NULLIF(customers.added_at, ''), excluded.added_at),
                    first_name = COALESCE(NULLIF(customers.first_name, ''), NULLIF(excluded.first_name, '')),
                    last_name = COALESCE(NULLIF(customers.last_name, ''), NULLIF(excluded.last_name, '')),
                    middle_name = COALESCE(NULLIF(customers.middle_name, ''), NULLIF(excluded.middle_name, '')),
                    phone = COALESCE(NULLIF(customers.phone, ''), NULLIF(excluded.phone, '')),
                    extra_fields = CASE
                        WHEN excluded.extra_fields = '{{}}' THEN customers.extra_fields
                        WHEN customers.extra_fields = '{{}}' THEN excluded.extra_fields
                        ELSE json_patch(excluded.extra_fields, customers.extra_fields)
                    END,
                    updated_at = datetime('now')
                """
            )

        if file_id is not None:
            conn.execute(
                """
                INSERT OR IGNORE INTO customer_files (customer_id, file_id)
                SELECT c.id, ?
                FROM customers c
                INNER JOIN _import_stage s ON c.email = s.email
                """,
                (file_id,),
            )

        return new_count, existing_count, updated_count

    def drop_staging_table(self, conn: sqlite3.Connection) -> None:
        conn.execute("DROP TABLE IF EXISTS _import_stage")

    def count_filtered(
        self, conn: sqlite3.Connection, where_sql: str, params: list[Any]
    ) -> int:
        row = conn.execute(
            f"SELECT COUNT(*) AS cnt FROM customers c WHERE {where_sql}",
            params,
        ).fetchone()
        return int(row["cnt"])

    def list_filtered(
        self,
        conn: sqlite3.Connection,
        *,
        where_sql: str,
        params: list[Any],
        page: int = 1,
        page_size: int = 50,
        sort_by: str = "id",
        sort_dir: str = "desc",
    ) -> tuple[list[dict[str, Any]], int]:
        sort_col = ALLOWED_SORT_COLUMNS.get(sort_by, "c.id")
        direction = "ASC" if sort_dir.lower() == "asc" else "DESC"
        offset = (page - 1) * page_size

        total = self.count_filtered(conn, where_sql, params)
        rows = conn.execute(
            f"""
            SELECT c.*
            FROM customers c
            WHERE {where_sql}
            ORDER BY {sort_col} {direction}, c.id DESC
            LIMIT ? OFFSET ?
            """,
            params + [page_size, offset],
        ).fetchall()

        items = [self._row_to_dict(r) for r in rows]
        if items:
            ids = [item["id"] for item in items]
            placeholders = ",".join("?" for _ in ids)

            file_rows = conn.execute(
                f"""
                SELECT cf.customer_id, sf.id, sf.original_name
                FROM customer_files cf
                INNER JOIN source_files sf ON sf.id = cf.file_id
                WHERE cf.customer_id IN ({placeholders})
                """,
                ids,
            ).fetchall()
            files_map: dict[int, list[dict[str, Any]]] = {}
            for fr in file_rows:
                files_map.setdefault(fr["customer_id"], []).append(
                    {"id": fr["id"], "name": fr["original_name"]}
                )

            ab_rows = conn.execute(
                f"""
                SELECT abc.customer_id, ab.id, ab.name
                FROM address_book_customers abc
                INNER JOIN address_books ab ON ab.id = abc.address_book_id
                WHERE abc.customer_id IN ({placeholders})
                """,
                ids,
            ).fetchall()
            ab_map: dict[int, list[dict[str, Any]]] = {}
            for ar in ab_rows:
                ab_map.setdefault(ar["customer_id"], []).append(
                    {"id": ar["id"], "name": ar["name"]}
                )

            for item in items:
                item["source_files"] = files_map.get(item["id"], [])
                item["address_books"] = ab_map.get(item["id"], [])

        return items, total

    def iter_filtered_for_export(
        self, conn: sqlite3.Connection, where_sql: str, params: list[Any]
    ) -> Iterator[dict[str, Any]]:
        cur = conn.execute(
            f"""
            SELECT c.email, c.email_status, c.rating, c.tags, c.added_at,
                   c.first_name, c.last_name, c.middle_name, c.phone, c.email_domain, c.extra_fields
            FROM customers c
            WHERE {where_sql}
            ORDER BY c.id ASC
            """,
            params,
        )
        while batch := cur.fetchmany(2000):
            for row in batch:
                tags_list = json.loads(row["tags"] or "[]")
                yield {
                    "email": row["email"],
                    "email_status": row["email_status"] or "",
                    "rating": "" if row["rating"] is None else row["rating"],
                    "tags": ", ".join(tags_list),
                    "added_at": row["added_at"] or "",
                    "first_name": row["first_name"] or "",
                    "last_name": row["last_name"] or "",
                    "middle_name": row["middle_name"] or "",
                    "phone": row["phone"] or "",
                    "email_domain": row["email_domain"] or "",
                    "extra_fields": json.loads(row["extra_fields"] or "{}"),
                }

    def get_all_tags(self, conn: sqlite3.Connection, limit: int = 100) -> list[dict[str, Any]]:
        rows = conn.execute(
            """
            SELECT j.value AS tag, COUNT(*) AS count
            FROM customers c, json_each(c.tags) j
            WHERE c.tags != '[]'
            GROUP BY j.value
            ORDER BY count DESC, j.value ASC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [{"tag": r["tag"], "count": r["count"]} for r in rows]

    def bulk_update_tags(
        self,
        conn: sqlite3.Connection,
        *,
        where_sql: str,
        params: list[Any],
        add_tags: list[str],
        remove_tags: list[str],
    ) -> int:
        affected = 0
        if add_tags:
            add_json = json.dumps(add_tags, ensure_ascii=False)
            cur = conn.execute(
                f"""
                UPDATE customers
                SET tags = COALESCE((
                        SELECT json_group_array(val)
                        FROM (
                            SELECT value AS val FROM json_each(customers.tags)
                            UNION
                            SELECT value AS val FROM json_each(?)
                            ORDER BY val
                        )
                    ), '[]'),
                    updated_at = datetime('now')
                WHERE id IN (SELECT c.id FROM customers c WHERE {where_sql})
                """,
                [add_json] + params,
            )
            affected = max(affected, cur.rowcount)

        if remove_tags:
            rem_lower = [t.lower() for t in remove_tags]
            rem_json = json.dumps(rem_lower, ensure_ascii=False)
            cur = conn.execute(
                f"""
                UPDATE customers
                SET tags = COALESCE((
                        SELECT json_group_array(value)
                        FROM json_each(customers.tags)
                        WHERE LOWER(value) NOT IN (SELECT value FROM json_each(?))
                    ), '[]'),
                    updated_at = datetime('now')
                WHERE id IN (SELECT c.id FROM customers c WHERE {where_sql})
                """,
                [rem_json] + params,
            )
            affected = max(affected, cur.rowcount)

        return affected

    def get_email_statuses(self, conn: sqlite3.Connection) -> list[dict[str, Any]]:
        rows = conn.execute(
            """
            SELECT email_status AS status, COUNT(*) AS count
            FROM customers
            WHERE email_status IS NOT NULL AND TRIM(email_status) != ''
            GROUP BY email_status
            ORDER BY count DESC
            """
        ).fetchall()
        return [{"status": r["status"], "count": r["count"]} for r in rows]

    def get_extra_keys(self, conn: sqlite3.Connection, limit: int = 50) -> list[str]:
        rows = conn.execute(
            """
            SELECT DISTINCT j.key
            FROM (
                SELECT extra_fields FROM customers
                WHERE extra_fields != '{}'
                LIMIT 5000
            ) sub,
            json_each(sub.extra_fields) j
            ORDER BY j.key ASC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [r["key"] for r in rows]

    def get_top_domains(self, conn: sqlite3.Connection, limit: int = 10) -> list[dict[str, Any]]:
        rows = conn.execute(
            """
            SELECT email_domain AS domain, COUNT(*) AS count
            FROM customers
            GROUP BY email_domain
            ORDER BY count DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [{"domain": r["domain"], "count": r["count"]} for r in rows]

    def delete_by_ids(self, conn: sqlite3.Connection, customer_ids: list[int]) -> int:
        if not customer_ids:
            return 0
        placeholders = ",".join("?" for _ in customer_ids)
        cur = conn.execute(f"DELETE FROM customers WHERE id IN ({placeholders})", customer_ids)
        return cur.rowcount

    def delete_by_filter(
        self, conn: sqlite3.Connection, where_sql: str, params: list[Any]
    ) -> int:
        cur = conn.execute(
            f"DELETE FROM customers WHERE id IN (SELECT c.id FROM customers c WHERE {where_sql})",
            params,
        )
        return cur.rowcount

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        d["extra_fields"] = json.loads(d.get("extra_fields") or "{}")
        d["tags"] = json.loads(d.get("tags") or "[]")
        return d
