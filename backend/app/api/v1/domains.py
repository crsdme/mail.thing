from fastapi import APIRouter, Query, Request

from app.api.schemas import DomainModeRequest, DomainRuleUpsertRequest

router = APIRouter(prefix="/domains", tags=["domains"])


@router.get("")
def get_domains_overview(
    request: Request,
    search: str = Query(default=""),
    limit: int = Query(default=100, ge=10, le=500),
):
    return request.app.state.container.domain_rule_service.get_overview(
        search=search, limit=limit
    )


@router.put("/mode")
def set_domain_mode(request: Request, payload: DomainModeRequest):
    return request.app.state.container.domain_rule_service.set_mode(payload.mode)


@router.post("/rules")
def upsert_domain_rule(request: Request, payload: DomainRuleUpsertRequest):
    return request.app.state.container.domain_rule_service.upsert_rule(
        pattern=payload.pattern,
        rule_type=payload.rule_type,
        note=payload.note,
    )


@router.delete("/rules/{rule_id}")
def delete_domain_rule(request: Request, rule_id: int):
    request.app.state.container.domain_rule_service.delete_rule(rule_id)
    return {"deleted": True}


@router.delete("/rules/by-pattern/{pattern:path}")
def delete_domain_rule_by_pattern(request: Request, pattern: str):
    request.app.state.container.domain_rule_service.delete_rule_by_pattern(pattern)
    return {"deleted": True}
