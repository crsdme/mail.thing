from typing import Any

from app.core.database import Database
from app.domain.exceptions import NotFoundError
from app.infrastructure.repositories.customer_repository import CustomerRepository
from app.infrastructure.repositories.segment_repository import SegmentRepository
from app.services.customer_service import parse_filter_group
from app.services.filter_builder import FilterBuilder


class SegmentService:
    def __init__(
        self,
        db: Database,
        segment_repo: SegmentRepository,
        customer_repo: CustomerRepository,
        filter_builder: FilterBuilder,
    ) -> None:
        self.db = db
        self.segment_repo = segment_repo
        self.customer_repo = customer_repo
        self.filter_builder = filter_builder

    def list_segments(self) -> list[dict[str, Any]]:
        with self.db.session() as conn:
            segments = self.segment_repo.list_all(conn)
            for seg in segments:
                group = parse_filter_group(seg["filter_rules"])
                where_sql, params = self.filter_builder.build(filter_group=group)
                seg["customers_count"] = self.customer_repo.count_filtered(conn, where_sql, params)
            return segments

    def get_segment(self, segment_id: int) -> dict[str, Any]:
        with self.db.session() as conn:
            seg = self.segment_repo.get_by_id(conn, segment_id)
            if not seg:
                raise NotFoundError(f"Сегмент #{segment_id} не найден")
            group = parse_filter_group(seg["filter_rules"])
            where_sql, params = self.filter_builder.build(filter_group=group)
            seg["customers_count"] = self.customer_repo.count_filtered(conn, where_sql, params)
            return seg

    def create_segment(
        self, *, name: str, description: str, filter_rules: dict[str, Any]
    ) -> dict[str, Any]:
        # Validate filter rules immediately
        group = parse_filter_group(filter_rules)
        self.filter_builder.build(filter_group=group)

        with self.db.session() as conn:
            seg_id = self.segment_repo.create(
                conn, name=name.strip(), description=description.strip(), filter_rules=filter_rules
            )
        return self.get_segment(seg_id)

    def update_segment(
        self, segment_id: int, *, name: str, description: str, filter_rules: dict[str, Any]
    ) -> dict[str, Any]:
        group = parse_filter_group(filter_rules)
        self.filter_builder.build(filter_group=group)

        with self.db.session() as conn:
            updated = self.segment_repo.update(
                conn,
                segment_id,
                name=name.strip(),
                description=description.strip(),
                filter_rules=filter_rules,
            )
            if not updated:
                raise NotFoundError(f"Сегмент #{segment_id} не найден")
        return self.get_segment(segment_id)

    def delete_segment(self, segment_id: int) -> None:
        with self.db.session() as conn:
            if not self.segment_repo.delete(conn, segment_id):
                raise NotFoundError(f"Сегмент #{segment_id} не найден")
