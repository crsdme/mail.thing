from typing import Any

from app.core.database import Database
from app.domain.exceptions import NotFoundError, ValidationError
from app.infrastructure.repositories.domain_rule_repository import DomainRuleRepository
from app.infrastructure.repositories.settings_repository import SettingsRepository


KEY_DOMAIN_MODE = "domain_filter_mode"


def normalize_domain_pattern(raw: str) -> str:
    s = raw.strip().lower().lstrip("@")
    if not s or " " in s:
        raise ValidationError(f"Некорректный домен или маска: '{raw}'")
    if s.startswith("."):
        s = "*" + s
    return s


def domain_matches_pattern(domain: str, pattern: str) -> bool:
    d = domain.lower()
    p = pattern.lower()
    if p.startswith("*."):
        suffix = p[1:]  # e.g. '.ru'
        return d.endswith(suffix) or d == p[2:]
    return d == p


def build_domain_sql_predicate(
    mode: str,
    rules: list[dict[str, Any]],
    col_expr: str = "c.email_domain",
) -> tuple[str | None, list[Any]]:
    """Build SQL condition matching ALLOWED domains according to active rules.

    Returns (allowed_sql, params). Returns (None, []) if no restrictions apply.
    """
    if mode == "whitelist":
        allow_patterns = [r["pattern"] for r in rules if r["rule_type"] == "allow"]
        if not allow_patterns:
            return None, []
        parts: list[str] = []
        params: list[Any] = []
        exact = [p for p in allow_patterns if not p.startswith("*.")]
        wildcards = [p for p in allow_patterns if p.startswith("*.")]
        if exact:
            placeholders = ",".join("?" for _ in exact)
            parts.append(f"{col_expr} IN ({placeholders})")
            params.extend(exact)
        for wp in wildcards:
            parts.append(f"({col_expr} LIKE ? OR {col_expr} = ?)")
            params.extend([f"%{wp[1:]}", wp[2:]])
        return f"({' OR '.join(parts)})", params

    # Default: blacklist mode
    block_patterns = [r["pattern"] for r in rules if r["rule_type"] == "block"]
    if not block_patterns:
        return None, []
    parts = []
    params = []
    exact = [p for p in block_patterns if not p.startswith("*.")]
    wildcards = [p for p in block_patterns if p.startswith("*.")]
    if exact:
        placeholders = ",".join("?" for _ in exact)
        parts.append(f"{col_expr} NOT IN ({placeholders})")
        params.extend(exact)
    for wp in wildcards:
        parts.append(f"({col_expr} NOT LIKE ? AND {col_expr} != ?)")
        params.extend([f"%{wp[1:]}", wp[2:]])
    return f"({' AND '.join(parts)})", params


class DomainRuleService:
    def __init__(
        self,
        db: Database,
        domain_repo: DomainRuleRepository,
        settings_repo: SettingsRepository,
    ) -> None:
        self.db = db
        self.domain_repo = domain_repo
        self.settings_repo = settings_repo

    def get_mode_and_rules(self) -> tuple[str, list[dict[str, Any]]]:
        with self.db.session() as conn:
            mode = self.settings_repo.get(conn, KEY_DOMAIN_MODE) or "whitelist"
            rules = self.domain_repo.list_rules(conn)
        return mode, rules

    def get_overview(self, search: str = "", limit: int = 100) -> dict[str, Any]:
        with self.db.session() as conn:
            mode = self.settings_repo.get(conn, KEY_DOMAIN_MODE) or "whitelist"
            rules = self.domain_repo.list_rules(conn)
            domains = self.domain_repo.list_customer_domains(conn, search=search, limit=limit)

        allow_patterns = [r["pattern"] for r in rules if r["rule_type"] == "allow"]
        block_patterns = [r["pattern"] for r in rules if r["rule_type"] == "block"]

        enriched: list[dict[str, Any]] = []
        for item in domains:
            d = item["domain"]
            matched_block = next((p for p in block_patterns if domain_matches_pattern(d, p)), None)
            matched_allow = next((p for p in allow_patterns if domain_matches_pattern(d, p)), None)
            if mode == "whitelist":
                effective = "allowed" if (not allow_patterns or matched_allow) else "blocked"
            else:
                effective = "blocked" if matched_block else "allowed"
            enriched.append({
                "domain": d,
                "count": item["count"],
                "effective_status": effective,
                "matched_rule": matched_allow if mode == "whitelist" else matched_block,
            })

        return {
            "mode": mode,
            "rules": rules,
            "domains": enriched,
        }

    def set_mode(self, mode: str) -> dict[str, Any]:
        if mode not in ("blacklist", "whitelist"):
            raise ValidationError("Режим должен быть 'blacklist' или 'whitelist'")
        with self.db.session() as conn:
            self.settings_repo.set(conn, KEY_DOMAIN_MODE, mode)
        return {"mode": mode}

    def upsert_rule(self, *, pattern: str, rule_type: str, note: str = "") -> dict[str, Any]:
        if rule_type not in ("allow", "block"):
            raise ValidationError("Тип правила должен быть 'allow' или 'block'")
        norm = normalize_domain_pattern(pattern)
        with self.db.session() as conn:
            return self.domain_repo.upsert_rule(
                conn, pattern=norm, rule_type=rule_type, note=note.strip()
            )

    def delete_rule(self, rule_id: int) -> None:
        with self.db.session() as conn:
            if not self.domain_repo.delete_rule(conn, rule_id):
                raise NotFoundError(f"Правило домена #{rule_id} не найдено")

    def delete_rule_by_pattern(self, pattern: str) -> None:
        norm = normalize_domain_pattern(pattern)
        with self.db.session() as conn:
            self.domain_repo.delete_by_pattern(conn, norm)
