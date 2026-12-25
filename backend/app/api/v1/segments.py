from fastapi import APIRouter, Query, Request
from fastapi.responses import StreamingResponse

from app.api.schemas import SegmentUpsertRequest

router = APIRouter(prefix="/segments", tags=["segments"])


@router.get("")
def list_segments(request: Request):
    return {"items": request.app.state.container.segment_service.list_segments()}


@router.post("")
def create_segment(request: Request, payload: SegmentUpsertRequest):
    return request.app.state.container.segment_service.create_segment(
        name=payload.name,
        description=payload.description,
        filter_rules=payload.filter_rules.model_dump(),
    )


@router.get("/{segment_id}")
def get_segment(request: Request, segment_id: int):
    return request.app.state.container.segment_service.get_segment(segment_id)


@router.put("/{segment_id}")
def update_segment(request: Request, segment_id: int, payload: SegmentUpsertRequest):
    return request.app.state.container.segment_service.update_segment(
        segment_id,
        name=payload.name,
        description=payload.description,
        filter_rules=payload.filter_rules.model_dump(),
    )


@router.delete("/{segment_id}")
def delete_segment(request: Request, segment_id: int):
    request.app.state.container.segment_service.delete_segment(segment_id)
    return {"deleted": True}


@router.get("/{segment_id}/customers")
def get_segment_customers(
    request: Request,
    segment_id: int,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
    search: str | None = None,
):
    seg = request.app.state.container.segment_service.get_segment(segment_id)
    return request.app.state.container.customer_service.query_customers(
        filter_rules=seg["filter_rules"],
        search=search,
        page=page,
        page_size=page_size,
    )


@router.get("/{segment_id}/export")
def export_segment(
    request: Request,
    segment_id: int,
    format: str = Query(default="csv", pattern="^(csv|txt)$"),
):
    seg = request.app.state.container.segment_service.get_segment(segment_id)
    stream = request.app.state.container.customer_service.stream_export(
        fmt=format,
        filter_rules=seg["filter_rules"],
    )
    media_type = "text/plain; charset=utf-8" if format == "txt" else "text/csv; charset=utf-8"
    filename = f"segment_{segment_id}.{format}"
    return StreamingResponse(
        stream,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
