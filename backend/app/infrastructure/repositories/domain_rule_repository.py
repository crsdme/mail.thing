import sqlite3
from typing import Any


class DomainRuleRepository:
    def list_rules(self, conn: sqlite3.Connection) -> list[dict[str, Any]]:
        rows = conn.execute(
            "SELECT * FROM domain_rules ORDER BY rule_type ASC, pattern ASC"
        ).fetchall()
        return [dict(r) for r in rows]

    def upsert_rule(
        self,
        conn: sqlite3.Connection,
        *,
        pattern: str,
        rule_type: str,
        note: str = "",
    ) -> dict[str, Any]:
        conn.execute(
            """
            INSERT INTO domain_rules (pattern, rule_type, note)
            VALUES (?, ?, ?)
            ON CONFLICT(pattern) DO UPDATE SET
                rule_type = excluded.rule_type,
                note = CASE WHEN excluded.note != '' THEN excluded.note ELSE domain_rules.note END
            """,
            (pattern, rule_type, note),
        )
        row = conn.execute(
            "SELECT * FROM domain_rules WHERE pattern = ?", (pattern,)
        ).fetchone()
        return dict(row)

    def delete_rule(self, conn: sqlite3.Connection, rule_id: int) -> bool:
        cur = conn.execute("DELETE FROM domain_rules WHERE id = ?", (rule_id,))
        return cur.rowcount > 0

    def delete_by_pattern(self, conn: sqlite3.Connection, pattern: str) -> bool:
        cur = conn.execute("DELETE FROM domain_rules WHERE pattern = ?", (pattern,))
        return cur.rowcount > 0

    def list_customer_domains(
        self, conn: sqlite3.Connection, search: str = "", limit: int = 100
    ) -> list[dict[str, Any]]:
        if search.strip():
            term = f"%{search.strip().lower()}%"
            rows = conn.execute(
                """
                SELECT email_domain AS domain, COUNT(*) AS count
                FROM customers
                WHERE email_domain LIKE ?
                GROUP BY email_domain
                ORDER BY count DESC, email_domain ASC
                LIMIT ?
                """,
                (term, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT email_domain AS domain, COUNT(*) AS count
                FROM customers
                GROUP BY email_domain
                ORDER BY count DESC, email_domain ASC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [{"domain": r["domain"], "count": r["count"]} for r in rows]
