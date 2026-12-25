from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from app.api.schemas import (
    BulkUpdateTagsRequest,
    CustomerExportRequest,
    CustomerQueryRequest,
    DeleteCustomersByFilterRequest,
    DeleteCustomersRequest,
)

router = APIRouter(prefix="/customers", tags=["customers"])


@router.post("/query")
def query_customers(request: Request, payload: CustomerQueryRequest):
    return request.app.state.container.customer_service.query_customers(
        filter_rules=payload.filter_rules.model_dump() if payload.filter_rules else None,
        search=payload.search,
        address_book_id=payload.address_book_id,
        page=payload.page,
        page_size=payload.page_size,
        sort_by=payload.sort_by,
        sort_dir=payload.sort_dir,
    )


@router.get("/metadata")
def get_customers_metadata(request: Request):
    return request.app.state.container.customer_service.get_metadata()


@router.post("/delete")
def delete_customers(request: Request, payload: DeleteCustomersRequest):
    deleted = request.app.state.container.customer_service.delete_customers(payload.customer_ids)
    return {"deleted": deleted}


@router.post("/delete-by-filter")
def delete_customers_by_filter(request: Request, payload: DeleteCustomersByFilterRequest):
    deleted = request.app.state.container.customer_service.delete_customers_by_filter(
        filter_rules=payload.filter_rules.model_dump() if payload.filter_rules else None,
        search=payload.search,
        address_book_id=payload.address_book_id,
    )
    return {"deleted": deleted}


@router.post("/tags")
def bulk_update_tags(request: Request, payload: BulkUpdateTagsRequest):
    updated = request.app.state.container.customer_service.bulk_update_tags(
        add_tags=payload.add_tags,
        remove_tags=payload.remove_tags,
        customer_ids=payload.customer_ids,
        filter_rules=payload.filter_rules.model_dump() if payload.filter_rules else None,
        search=payload.search,
    )
    return {"updated": updated}


@router.post("/export")
def export_customers(request: Request, payload: CustomerExportRequest):
    stream = request.app.state.container.customer_service.stream_export(
        fmt=payload.format,
        filter_rules=payload.filter_rules.model_dump() if payload.filter_rules else None,
        search=payload.search,
        address_book_id=payload.address_book_id,
    )
    media_type = "text/plain; charset=utf-8" if payload.format == "txt" else "text/csv; charset=utf-8"
    filename = f"customers_export.{payload.format}"
    return StreamingResponse(
        stream,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
