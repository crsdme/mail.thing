from fastapi import APIRouter, Query, Request
from fastapi.responses import StreamingResponse

from app.api.schemas import (
    AddressBookAddByFilterRequest,
    AddressBookAddByIdsRequest,
    AddressBookAddFromSegmentRequest,
    AddressBookUpsertRequest,
)

router = APIRouter(prefix="/address-books", tags=["address-books"])


@router.get("")
def list_address_books(request: Request):
    return {"items": request.app.state.container.address_book_service.list_books()}


@router.post("")
def create_address_book(request: Request, payload: AddressBookUpsertRequest):
    return request.app.state.container.address_book_service.create_book(
        name=payload.name,
        description=payload.description,
    )


@router.get("/{book_id}")
def get_address_book(request: Request, book_id: int):
    return request.app.state.container.address_book_service.get_book(book_id)


@router.put("/{book_id}")
def update_address_book(request: Request, book_id: int, payload: AddressBookUpsertRequest):
    return request.app.state.container.address_book_service.update_book(
        book_id,
        name=payload.name,
        description=payload.description,
    )


@router.delete("/{book_id}")
def delete_address_book(request: Request, book_id: int):
    request.app.state.container.address_book_service.delete_book(book_id)
    return {"deleted": True}


@router.get("/{book_id}/customers")
def get_book_customers(
    request: Request,
    book_id: int,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
    search: str | None = None,
):
    request.app.state.container.address_book_service.get_book(book_id)
    return request.app.state.container.customer_service.query_customers(
        address_book_id=book_id,
        search=search,
        page=page,
        page_size=page_size,
    )


@router.post("/{book_id}/customers/add-ids")
def add_customers_by_ids(
    request: Request, book_id: int, payload: AddressBookAddByIdsRequest
):
    return request.app.state.container.address_book_service.add_customers_by_ids(
        book_id, payload.customer_ids
    )


@router.post("/{book_id}/customers/add-by-filter")
def add_customers_by_filter(
    request: Request, book_id: int, payload: AddressBookAddByFilterRequest
):
    return request.app.state.container.address_book_service.add_customers_by_filter(
        book_id,
        filter_rules=payload.filter_rules.model_dump() if payload.filter_rules else None,
        search=payload.search,
    )


@router.post("/{book_id}/customers/add-from-segment")
def add_customers_from_segment(
    request: Request, book_id: int, payload: AddressBookAddFromSegmentRequest
):
    return request.app.state.container.address_book_service.add_customers_from_segment(
        book_id,
        payload.segment_id,
        target_total=payload.target_total,
        order_by=payload.order_by,
    )


@router.post("/{book_id}/customers/remove")
def remove_customers_from_book(
    request: Request, book_id: int, payload: AddressBookAddByIdsRequest
):
    return request.app.state.container.address_book_service.remove_customers(
        book_id, payload.customer_ids
    )


@router.get("/{book_id}/export")
def export_address_book(
    request: Request,
    book_id: int,
    format: str = Query(default="csv", pattern="^(csv|txt)$"),
):
    request.app.state.container.address_book_service.get_book(book_id)
    stream = request.app.state.container.customer_service.stream_export(
        fmt=format,
        address_book_id=book_id,
    )
    media_type = "text/plain; charset=utf-8" if format == "txt" else "text/csv; charset=utf-8"
    filename = f"address_book_{book_id}.{format}"
    return StreamingResponse(
        stream,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
