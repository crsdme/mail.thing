import sqlite3
from typing import Any


class AddressBookRepository:
    def create(self, conn: sqlite3.Connection, *, name: str, description: str) -> int:
        cur = conn.execute(
            "INSERT INTO address_books (name, description) VALUES (?, ?)",
            (name, description),
        )
        return int(cur.lastrowid)

    def get_by_id(self, conn: sqlite3.Connection, book_id: int) -> dict[str, Any] | None:
        row = conn.execute(
            """
            SELECT ab.*,
                   (SELECT COUNT(*) FROM address_book_customers abc WHERE abc.address_book_id = ab.id) AS customers_count
            FROM address_books ab
            WHERE ab.id = ?
            """,
            (book_id,),
        ).fetchone()
        return dict(row) if row else None

    def list_all(self, conn: sqlite3.Connection) -> list[dict[str, Any]]:
        rows = conn.execute(
            """
            SELECT ab.*,
                   (SELECT COUNT(*) FROM address_book_customers abc WHERE abc.address_book_id = ab.id) AS customers_count
            FROM address_books ab
            ORDER BY ab.updated_at DESC, ab.id DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]

    def update(
        self, conn: sqlite3.Connection, book_id: int, *, name: str, description: str
    ) -> bool:
        cur = conn.execute(
            """
            UPDATE address_books
            SET name = ?, description = ?, updated_at = datetime('now')
            WHERE id = ?
            """,
            (name, description, book_id),
        )
        return cur.rowcount > 0

    def delete(self, conn: sqlite3.Connection, book_id: int) -> bool:
        cur = conn.execute("DELETE FROM address_books WHERE id = ?", (book_id,))
        return cur.rowcount > 0

    def add_customer_ids(
        self, conn: sqlite3.Connection, book_id: int, customer_ids: list[int]
    ) -> int:
        if not customer_ids:
            return 0
        before = conn.total_changes
        conn.executemany(
            "INSERT OR IGNORE INTO address_book_customers (address_book_id, customer_id) VALUES (?, ?)",
            [(book_id, cid) for cid in customer_ids],
        )
        added = conn.total_changes - before
        conn.execute(
            "UPDATE address_books SET updated_at = datetime('now') WHERE id = ?",
            (book_id,),
        )
        return added

    def add_by_filter(
        self,
        conn: sqlite3.Connection,
        book_id: int,
        where_sql: str,
        params: list[Any],
        *,
        limit: int | None = None,
        order_by: str = "rating_desc",
    ) -> int:
        order_clauses = {
            "rating_desc": "COALESCE(c.rating, -1) DESC, COALESCE(c.added_at, '') DESC, c.id DESC",
            "added_desc": "COALESCE(c.added_at, '') DESC, c.id DESC",
            "random": "RANDOM()",
            "id_desc": "c.id DESC",
        }
        order_sql = order_clauses.get(order_by, order_clauses["rating_desc"])
        limit_sql = ""
        exec_params: list[Any] = [book_id] + params + [book_id]
        if limit is not None:
            if limit <= 0:
                return 0
            limit_sql = "LIMIT ?"
            exec_params.append(limit)

        before = conn.total_changes
        conn.execute(
            f"""
            INSERT OR IGNORE INTO address_book_customers (address_book_id, customer_id)
            SELECT ?, c.id
            FROM customers c
            WHERE ({where_sql})
              AND NOT EXISTS (
                  SELECT 1 FROM address_book_customers abc
                  WHERE abc.address_book_id = ? AND abc.customer_id = c.id
              )
            ORDER BY {order_sql}
            {limit_sql}
            """,
            exec_params,
        )
        added = conn.total_changes - before
        conn.execute(
            "UPDATE address_books SET updated_at = datetime('now') WHERE id = ?",
            (book_id,),
        )
        return added

    def remove_customer_ids(
        self, conn: sqlite3.Connection, book_id: int, customer_ids: list[int]
    ) -> int:
        if not customer_ids:
            return 0
        placeholders = ",".join("?" for _ in customer_ids)
        cur = conn.execute(
            f"DELETE FROM address_book_customers WHERE address_book_id = ? AND customer_id IN ({placeholders})",
            [book_id] + customer_ids,
        )
        conn.execute(
            "UPDATE address_books SET updated_at = datetime('now') WHERE id = ?",
            (book_id,),
        )
        return cur.rowcount
