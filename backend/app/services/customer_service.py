import csv
import io
from typing import Any, Iterator

from app.core.database import Database
from app.domain.models import FilterCondition, FilterGroup
from app.infrastructure.repositories.customer_repository import CustomerRepository
from app.services.filter_builder import FilterBuilder


def parse_filter_group(raw: dict[str, Any] | None) -> FilterGroup | None:
    if not raw:
        return None
    conditions = [
        FilterCondition(
            field=c["field"],
            operator=c["operator"],
            value=c.get("value"),
        )
        for c in raw.get("conditions", [])
        if c.get("field") and c.get("operator")
    ]
    return FilterGroup(match=raw.get("match", "AND"), conditions=conditions)


class CustomerService:
    def __init__(
        self,
        db: Database,
        customer_repo: CustomerRepository,
        filter_builder: FilterBuilder,
    ) -> None:
        self.db = db
        self.customer_repo = customer_repo
        self.filter_builder = filter_builder

    def query_customers(
        self,
        *,
        filter_rules: dict[str, Any] | None = None,
        search: str | None = None,
        address_book_id: int | None = None,
        page: int = 1,
        page_size: int = 50,
        sort_by: str = "id",
        sort_dir: str = "desc",
    ) -> dict[str, Any]:
        group = parse_filter_group(filter_rules)
        where_sql, params = self.filter_builder.build(
            filter_group=group,
            search=search,
            address_book_id=address_book_id,
        )
        with self.db.session() as conn:
            items, total = self.customer_repo.list_filtered(
                conn,
                where_sql=where_sql,
                params=params,
                page=page,
                page_size=page_size,
                sort_by=sort_by,
                sort_dir=sort_dir,
            )
        return {
            "items": items,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": max(1, (total + page_size - 1) // page_size),
        }

    def get_metadata(self) -> dict[str, Any]:
        with self.db.session() as conn:
            return {
                "extra_keys": self.customer_repo.get_extra_keys(conn),
                "top_domains": self.customer_repo.get_top_domains(conn, limit=15),
                "email_statuses": self.customer_repo.get_email_statuses(conn),
                "tags": self.customer_repo.get_all_tags(conn),
            }

    def bulk_update_tags(
        self,
        *,
        add_tags: list[str],
        remove_tags: list[str],
        customer_ids: list[int] | None = None,
        filter_rules: dict[str, Any] | None = None,
        search: str | None = None,
    ) -> int:
        clean_add = [t.strip() for t in add_tags if t.strip()]
        clean_rem = [t.strip() for t in remove_tags if t.strip()]
        if not clean_add and not clean_rem:
            return 0

        if customer_ids:
            placeholders = ",".join("?" for _ in customer_ids)
            where_sql = f"c.id IN ({placeholders})"
            params: list[Any] = list(customer_ids)
        else:
            group = parse_filter_group(filter_rules)
            where_sql, params = self.filter_builder.build(filter_group=group, search=search)

        with self.db.session() as conn:
            return self.customer_repo.bulk_update_tags(
                conn,
                where_sql=where_sql,
                params=params,
                add_tags=clean_add,
                remove_tags=clean_rem,
            )

    def delete_customers(self, customer_ids: list[int]) -> int:
        with self.db.session() as conn:
            return self.customer_repo.delete_by_ids(conn, customer_ids)

    def delete_customers_by_filter(
        self,
        *,
        filter_rules: dict[str, Any] | None = None,
        search: str | None = None,
        address_book_id: int | None = None,
    ) -> int:
        group = parse_filter_group(filter_rules)
        where_sql, params = self.filter_builder.build(
            filter_group=group,
            search=search,
            address_book_id=address_book_id,
        )
        with self.db.session() as conn:
            return self.customer_repo.delete_by_filter(conn, where_sql, params)

    def stream_export(
        self,
        *,
        fmt: str = "csv",
        filter_rules: dict[str, Any] | None = None,
        search: str | None = None,
        address_book_id: int | None = None,
    ) -> Iterator[bytes]:
        group = parse_filter_group(filter_rules)
        where_sql, params = self.filter_builder.build(
            filter_group=group,
            search=search,
            address_book_id=address_book_id,
        )
        conn = self.db.connect()
        try:
            if fmt == "txt":
                for row in self.customer_repo.iter_filtered_for_export(conn, where_sql, params):
                    yield (row["email"] + "\n").encode("utf-8")
            else:
                # UTF-8 BOM for Excel compatibility
                yield b"\xef\xbb\xbf"
                buf = io.StringIO()
                writer = csv.writer(buf)
                writer.writerow([
                    "email",
                    "email_status",
                    "rating",
                    "tags",
                    "added_at",
                    "last_name",
                    "first_name",
                    "middle_name",
                    "phone",
                    "email_domain",
                ])
                yield buf.getvalue().encode("utf-8")
                buf.seek(0)
                buf.truncate(0)

                for row in self.customer_repo.iter_filtered_for_export(conn, where_sql, params):
                    writer.writerow([
                        row["email"],
                        row["email_status"],
                        row["rating"],
                        row["tags"],
                        row["added_at"],
                        row["last_name"],
                        row["first_name"],
                        row["middle_name"],
                        row["phone"],
                        row["email_domain"],
                    ])
                    if buf.tell() >= 32_768:
                        yield buf.getvalue().encode("utf-8")
                        buf.seek(0)
                        buf.truncate(0)
                if buf.tell() > 0:
                    yield buf.getvalue().encode("utf-8")
        finally:
            conn.close()
