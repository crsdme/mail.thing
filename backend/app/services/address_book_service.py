from typing import Any

from app.core.database import Database
from app.domain.exceptions import NotFoundError
from app.infrastructure.repositories.address_book_repository import AddressBookRepository
from app.infrastructure.repositories.segment_repository import SegmentRepository
from app.services.customer_service import parse_filter_group
from app.services.filter_builder import FilterBuilder


class AddressBookService:
    def __init__(
        self,
        db: Database,
        book_repo: AddressBookRepository,
        segment_repo: SegmentRepository,
        filter_builder: FilterBuilder,
    ) -> None:
        self.db = db
        self.book_repo = book_repo
        self.segment_repo = segment_repo
        self.filter_builder = filter_builder

    def list_books(self) -> list[dict[str, Any]]:
        with self.db.session() as conn:
            return self.book_repo.list_all(conn)

    def get_book(self, book_id: int) -> dict[str, Any]:
        with self.db.session() as conn:
            book = self.book_repo.get_by_id(conn, book_id)
            if not book:
                raise NotFoundError(f"Адресная книга #{book_id} не найдена")
            return book

    def create_book(self, *, name: str, description: str) -> dict[str, Any]:
        with self.db.session() as conn:
            book_id = self.book_repo.create(
                conn, name=name.strip(), description=description.strip()
            )
            return self.book_repo.get_by_id(conn, book_id)  # type: ignore[return-value]

    def update_book(self, book_id: int, *, name: str, description: str) -> dict[str, Any]:
        with self.db.session() as conn:
            if not self.book_repo.update(
                conn, book_id, name=name.strip(), description=description.strip()
            ):
                raise NotFoundError(f"Адресная книга #{book_id} не найдена")
            return self.book_repo.get_by_id(conn, book_id)  # type: ignore[return-value]

    def delete_book(self, book_id: int) -> None:
        with self.db.session() as conn:
            if not self.book_repo.delete(conn, book_id):
                raise NotFoundError(f"Адресная книга #{book_id} не найдена")

    def add_customers_by_ids(self, book_id: int, customer_ids: list[int]) -> dict[str, Any]:
        with self.db.session() as conn:
            if not self.book_repo.get_by_id(conn, book_id):
                raise NotFoundError(f"Адресная книга #{book_id} не найдена")
            added = self.book_repo.add_customer_ids(conn, book_id, customer_ids)
            book = self.book_repo.get_by_id(conn, book_id)
        return {"added": added, "book": book}

    def add_customers_by_filter(
        self,
        book_id: int,
        *,
        filter_rules: dict[str, Any] | None = None,
        search: str | None = None,
    ) -> dict[str, Any]:
        group = parse_filter_group(filter_rules)
        where_sql, params = self.filter_builder.build(filter_group=group, search=search)
        with self.db.session() as conn:
            if not self.book_repo.get_by_id(conn, book_id):
                raise NotFoundError(f"Адресная книга #{book_id} не найдена")
            added = self.book_repo.add_by_filter(conn, book_id, where_sql, params)
            book = self.book_repo.get_by_id(conn, book_id)
        return {"added": added, "book": book}

    def add_customers_from_segment(
        self,
        book_id: int,
        segment_id: int,
        *,
        target_total: int | None = None,
        order_by: str = "rating_desc",
    ) -> dict[str, Any]:
        with self.db.session() as conn:
            book_before = self.book_repo.get_by_id(conn, book_id)
            if not book_before:
                raise NotFoundError(f"Адресная книга #{book_id} не найдена")
            seg = self.segment_repo.get_by_id(conn, segment_id)
            if not seg:
                raise NotFoundError(f"Сегмент #{segment_id} не найден")
            group = parse_filter_group(seg["filter_rules"])
            where_sql, params = self.filter_builder.build(filter_group=group)

            limit: int | None = None
            if target_total is not None:
                remaining = max(0, target_total - int(book_before["customers_count"]))
                limit = remaining

            added = self.book_repo.add_by_filter(
                conn, book_id, where_sql, params, limit=limit, order_by=order_by
            )
            book = self.book_repo.get_by_id(conn, book_id)
        return {"added": added, "book": book}

    def remove_customers(self, book_id: int, customer_ids: list[int]) -> dict[str, Any]:
        with self.db.session() as conn:
            if not self.book_repo.get_by_id(conn, book_id):
                raise NotFoundError(f"Адресная книга #{book_id} не найдена")
            removed = self.book_repo.remove_customer_ids(conn, book_id, customer_ids)
            book = self.book_repo.get_by_id(conn, book_id)
        return {"removed": removed, "book": book}
