import re
from typing import Any, Callable

from app.domain.exceptions import ValidationError
from app.domain.models import FilterCondition, FilterGroup, UNSENDABLE_EMAIL_STATUSES
from app.services.domain_rule_service import build_domain_sql_predicate


DIRECT_FIELDS = {
    "email": "c.email",
    "email_domain": "c.email_domain",
    "email_status": "c.email_status",
    "first_name": "c.first_name",
    "last_name": "c.last_name",
    "middle_name": "c.middle_name",
    "phone": "c.phone",
}

EXTRA_KEY_RE = re.compile(r"^[a-zA-Z0-9_\- .а-яА-ЯёЁіїєґІЇЄҐ]+$")


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class FilterBuilder:
    """Builds safe, parameterized SQL WHERE clauses from structured filter rules."""

    def __init__(
        self,
        domain_rules_provider: Callable[[], tuple[str, list[dict[str, Any]]]] | None = None,
    ) -> None:
        self._domain_rules_provider = domain_rules_provider

    def build(
        self,
        filter_group: FilterGroup | None = None,
        search: str | None = None,
        address_book_id: int | None = None,
    ) -> tuple[str, list[Any]]:
        clauses: list[str] = []
        params: list[Any] = []

        if address_book_id is not None:
            clauses.append(
                "EXISTS (SELECT 1 FROM address_book_customers abc "
                "WHERE abc.customer_id = c.id AND abc.address_book_id = ?)"
            )
            params.append(address_book_id)

        if search and search.strip():
            term = f"%{_escape_like(search.strip().lower())}%"
            clauses.append(
                "(LOWER(c.email) LIKE ? ESCAPE '\\' "
                "OR LOWER(COALESCE(c.first_name, '')) LIKE ? ESCAPE '\\' "
                "OR LOWER(COALESCE(c.last_name, '')) LIKE ? ESCAPE '\\' "
                "OR LOWER(COALESCE(c.middle_name, '')) LIKE ? ESCAPE '\\' "
                "OR LOWER(COALESCE(c.phone, '')) LIKE ? ESCAPE '\\')"
            )
            params.extend([term, term, term, term, term])

        if filter_group and filter_group.conditions:
            group_clauses: list[str] = []
            for cond in filter_group.conditions:
                sql_part, cond_params = self._build_condition(cond)
                if sql_part:
                    group_clauses.append(sql_part)
                    params.extend(cond_params)

            if group_clauses:
                joiner = " OR " if filter_group.match.upper() == "OR" else " AND "
                clauses.append(f"({joiner.join(group_clauses)})")

        if not clauses:
            return "1=1", params
        return " AND ".join(clauses), params

    def _build_condition(self, cond: FilterCondition) -> tuple[str, list[Any]]:
        field = cond.field.strip()
        op = cond.operator.strip().lower()
        val = cond.value

        if field == "file_id":
            return self._build_relation_condition(
                table="customer_files",
                fk_col="file_id",
                op=op,
                val=val,
            )

        if field == "address_book_id":
            return self._build_relation_condition(
                table="address_book_customers",
                fk_col="address_book_id",
                op=op,
                val=val,
            )

        if field == "can_send":
            return self._build_can_send_condition(op, val)

        if field == "email_quality":
            return self._build_email_quality_condition(op, val)

        if field == "rating":
            return self._build_rating_condition(op, val)

        if field == "tags":
            return self._build_tags_condition(op, val)

        if field == "added_at":
            return self._build_date_condition("c.added_at", op, val)

        if field in DIRECT_FIELDS:
            col_expr = DIRECT_FIELDS[field]
            return self._build_text_condition(col_expr, op, val, is_lowercase_col=field in ("email", "email_domain"))

        if field.startswith("extra."):
            extra_key = field[6:].strip()
            if not extra_key or not EXTRA_KEY_RE.match(extra_key):
                raise ValidationError(f"Недопустимое имя дополнительного поля: '{extra_key}'")
            json_path = f'$."{extra_key}"'
            col_expr = "json_extract(c.extra_fields, ?)"
            return self._build_text_condition(col_expr, op, val, prefix_params=[json_path])

        raise ValidationError(f"Неизвестное поле фильтрации: '{field}'")

    def _build_can_send_condition(self, op: str, val: Any) -> tuple[str, list[Any]]:
        placeholders = ",".join("?" for _ in UNSENDABLE_EMAIL_STATUSES)
        raw = str(val or "yes").strip().lower()
        want_sendable = raw in ("yes", "true", "1", "sendable")
        if op == "neq":
            want_sendable = not want_sendable

        dom_sql: str | None = None
        dom_params: list[Any] = []
        if self._domain_rules_provider:
            mode, rules = self._domain_rules_provider()
            dom_sql, dom_params = build_domain_sql_predicate(mode, rules, "c.email_domain")

        if want_sendable:
            base = (
                f"c.email_error IS NULL "
                f"AND (c.email_status IS NULL OR TRIM(c.email_status) = '' OR LOWER(TRIM(c.email_status)) NOT IN ({placeholders}))"
            )
            params: list[Any] = list(UNSENDABLE_EMAIL_STATUSES)
            if dom_sql:
                base = f"{base} AND {dom_sql}"
                params.extend(dom_params)
            return f"({base})", params

        base = (
            f"c.email_error IS NOT NULL "
            f"OR (c.email_status IS NOT NULL AND LOWER(TRIM(c.email_status)) IN ({placeholders}))"
        )
        params = list(UNSENDABLE_EMAIL_STATUSES)
        if dom_sql:
            base = f"{base} OR NOT ({dom_sql})"
            params.extend(dom_params)
        return f"({base})", params

    def _build_email_quality_condition(self, op: str, val: Any) -> tuple[str, list[Any]]:
        raw = str(val or "valid").strip().lower()
        negate = op == "neq"
        if raw == "valid":
            return ("c.email_error IS NOT NULL" if negate else "c.email_error IS NULL"), []
        if raw == "invalid":
            return ("c.email_error IS NULL" if negate else "c.email_error IS NOT NULL"), []
        if negate:
            return "(c.email_error IS NULL OR c.email_error != ?)", [raw]
        return "c.email_error = ?", [raw]

    def _build_rating_condition(self, op: str, val: Any) -> tuple[str, list[Any]]:
        if op == "is_empty":
            return "c.rating IS NULL", []
        if op == "is_not_empty":
            return "c.rating IS NOT NULL", []
        if val is None or str(val).strip() == "":
            return "", []
        try:
            num = int(val)
        except (TypeError, ValueError) as exc:
            raise ValidationError(f"Рейтинг должен быть числом от 0 до 5, получено: '{val}'") from exc

        op_map = {
            "eq": "=",
            "neq": "!=",
            "gte": ">=",
            "lte": "<=",
            "gt": ">",
            "lt": "<",
        }
        sql_op = op_map.get(op)
        if not sql_op:
            raise ValidationError(f"Неподдерживаемый оператор '{op}' для рейтинга")
        if op == "neq":
            return f"(c.rating IS NULL OR c.rating != ?)", [num]
        return f"c.rating {sql_op} ?", [num]

    def _build_tags_condition(self, op: str, val: Any) -> tuple[str, list[Any]]:
        if op == "is_empty":
            return "(c.tags IS NULL OR c.tags = '[]')", []
        if op == "is_not_empty":
            return "(c.tags IS NOT NULL AND c.tags != '[]')", []

        raw_items = val if isinstance(val, list) else [v.strip() for v in str(val or "").split(",")]
        items = [str(v).strip().lower() for v in raw_items if str(v).strip()]
        if not items:
            return "", []
        placeholders = ",".join("?" for _ in items)

        if op in ("eq", "contains", "in"):
            return (
                f"EXISTS (SELECT 1 FROM json_each(c.tags) j WHERE LOWER(j.value) IN ({placeholders}))",
                items,
            )
        if op in ("neq", "not_contains", "not_in"):
            return (
                f"NOT EXISTS (SELECT 1 FROM json_each(c.tags) j WHERE LOWER(j.value) IN ({placeholders}))",
                items,
            )
        raise ValidationError(f"Неподдерживаемый оператор '{op}' для тегов")

    def _build_date_condition(self, col_expr: str, op: str, val: Any) -> tuple[str, list[Any]]:
        if op == "is_empty":
            return f"({col_expr} IS NULL OR TRIM({col_expr}) = '')", []
        if op == "is_not_empty":
            return f"({col_expr} IS NOT NULL AND TRIM({col_expr}) != '')", []
        s = str(val or "").strip()
        if not s:
            return "", []
        if op == "eq":
            return f"substr({col_expr}, 1, 10) = ?", [s[:10]]
        if op == "gte":
            return f"{col_expr} >= ?", [s[:10] + " 00:00:00" if len(s) == 10 else s]
        if op == "lte":
            return f"{col_expr} <= ?", [s[:10] + " 23:59:59" if len(s) == 10 else s]
        raise ValidationError(f"Неподдерживаемый оператор '{op}' для даты добавления")

    def _build_relation_condition(
        self, table: str, fk_col: str, op: str, val: Any
    ) -> tuple[str, list[Any]]:
        if op in ("eq", "in"):
            ids = val if isinstance(val, list) else [val]
            clean_ids = [int(x) for x in ids if str(x).strip() != ""]
            if not clean_ids:
                return "", []
            placeholders = ",".join("?" for _ in clean_ids)
            return (
                f"EXISTS (SELECT 1 FROM {table} rel WHERE rel.customer_id = c.id AND rel.{fk_col} IN ({placeholders}))",
                clean_ids,
            )
        if op in ("neq", "not_in"):
            ids = val if isinstance(val, list) else [val]
            clean_ids = [int(x) for x in ids if str(x).strip() != ""]
            if not clean_ids:
                return "", []
            placeholders = ",".join("?" for _ in clean_ids)
            return (
                f"NOT EXISTS (SELECT 1 FROM {table} rel WHERE rel.customer_id = c.id AND rel.{fk_col} IN ({placeholders}))",
                clean_ids,
            )
        raise ValidationError(f"Неподдерживаемый оператор '{op}' для фильтра по связи '{fk_col}'")

    def _build_text_condition(
        self,
        col_expr: str,
        op: str,
        val: Any,
        prefix_params: list[Any] | None = None,
        is_lowercase_col: bool = False,
    ) -> tuple[str, list[Any]]:
        pre = list(prefix_params or [])

        if op == "is_empty":
            return f"({col_expr} IS NULL OR TRIM(CAST({col_expr} AS TEXT)) = '')", pre + pre
        if op == "is_not_empty":
            return f"({col_expr} IS NOT NULL AND TRIM(CAST({col_expr} AS TEXT)) != '')", pre + pre

        str_val = "" if val is None else str(val).strip()
        lhs = col_expr if is_lowercase_col else f"LOWER(COALESCE(CAST({col_expr} AS TEXT), ''))"
        rhs_val = str_val.lower()

        if op == "eq":
            return f"{lhs} = ?", pre + [rhs_val]
        if op == "neq":
            return f"{lhs} != ?", pre + [rhs_val]
        if op == "contains":
            return f"{lhs} LIKE ? ESCAPE '\\'", pre + [f"%{_escape_like(rhs_val)}%"]
        if op == "not_contains":
            return f"{lhs} NOT LIKE ? ESCAPE '\\'", pre + [f"%{_escape_like(rhs_val)}%"]
        if op == "starts_with":
            return f"{lhs} LIKE ? ESCAPE '\\'", pre + [f"{_escape_like(rhs_val)}%"]
        if op == "ends_with":
            return f"{lhs} LIKE ? ESCAPE '\\'", pre + [f"%{_escape_like(rhs_val)}"]
        if op == "in":
            raw_items = val if isinstance(val, list) else [v.strip() for v in str_val.split(",")]
            items = [str(v).strip().lower() for v in raw_items if str(v).strip()]
            if not items:
                return "", []
            placeholders = ",".join("?" for _ in items)
            return f"{lhs} IN ({placeholders})", pre + items
        if op == "not_in":
            raw_items = val if isinstance(val, list) else [v.strip() for v in str_val.split(",")]
            items = [str(v).strip().lower() for v in raw_items if str(v).strip()]
            if not items:
                return "", []
            placeholders = ",".join("?" for _ in items)
            return f"{lhs} NOT IN ({placeholders})", pre + items

        raise ValidationError(f"Неподдерживаемый оператор фильтрации: '{op}'")
