from typing import Any

from app.core.database import Database
from app.domain.models import UNSENDABLE_EMAIL_STATUSES
from app.infrastructure.repositories.customer_repository import CustomerRepository
from app.services.domain_rule_service import DomainRuleService, build_domain_sql_predicate


class StatsService:
    def __init__(
        self,
        db: Database,
        customer_repo: CustomerRepository,
        domain_rule_service: DomainRuleService | None = None,
    ) -> None:
        self.db = db
        self.customer_repo = customer_repo
        self.domain_rule_service = domain_rule_service

    def get_dashboard_stats(self) -> dict[str, Any]:
        placeholders = ",".join("?" for _ in UNSENDABLE_EMAIL_STATUSES)
        dom_clause = ""
        dom_params: list[Any] = []
        if self.domain_rule_service:
            mode, rules = self.domain_rule_service.get_mode_and_rules()
            dom_sql, dp = build_domain_sql_predicate(mode, rules, "email_domain")
            if dom_sql:
                dom_clause = f" OR NOT ({dom_sql})"
                dom_params = dp

        with self.db.session() as conn:
            totals = conn.execute(
                f"""
                SELECT
                    (SELECT COUNT(*) FROM customers) AS total_customers,
                    (SELECT COUNT(*) FROM customers WHERE email_error IS NOT NULL OR (email_status IS NOT NULL AND LOWER(TRIM(email_status)) IN ({placeholders})){dom_clause}) AS unsendable_count,
                    (SELECT COUNT(*) FROM customers WHERE phone IS NOT NULL AND TRIM(phone) != '') AS with_phone,
                    (SELECT COUNT(*) FROM customers WHERE first_name IS NOT NULL AND TRIM(first_name) != '') AS with_name,
                    (SELECT COUNT(*) FROM source_files WHERE status = 'completed') AS total_files,
                    (SELECT COUNT(*) FROM segments) AS total_segments,
                    (SELECT COUNT(*) FROM address_books) AS total_address_books
                """,
                list(UNSENDABLE_EMAIL_STATUSES) + dom_params,
            ).fetchone()
            top_domains = self.customer_repo.get_top_domains(conn, limit=8)
            email_statuses = self.customer_repo.get_email_statuses(conn)
            recent_files = conn.execute(
                """
                SELECT id, original_name, status, total_rows, imported_new, updated_existing, merged_duplicates, duration_ms, created_at
                FROM source_files
                ORDER BY created_at DESC, id DESC
                LIMIT 5
                """
            ).fetchall()

        total_customers = totals["total_customers"]
        unsendable_count = totals["unsendable_count"]
        return {
            "total_customers": total_customers,
            "sendable_count": total_customers - unsendable_count,
            "unsendable_count": unsendable_count,
            "with_phone": totals["with_phone"],
            "with_name": totals["with_name"],
            "total_files": totals["total_files"],
            "total_segments": totals["total_segments"],
            "total_address_books": totals["total_address_books"],
            "top_domains": top_domains,
            "email_statuses": email_statuses,
            "recent_files": [dict(r) for r in recent_files],
        }
