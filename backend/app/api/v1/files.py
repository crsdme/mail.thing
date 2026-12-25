from dataclasses import asdict
from fastapi import APIRouter, File, Request, UploadFile

from app.api.schemas import ExecuteImportRequest

router = APIRouter(prefix="/files", tags=["files"])


@router.get("")
def list_files(request: Request):
    return {
        "items": request.app.state.container.import_service.list_files(),
        "supported_extensions": request.app.state.container.parsers.supported_extensions,
    }


@router.post("/upload")
def upload_file(request: Request, file: UploadFile = File(...)):
    filename = file.filename or "upload.csv"
    return request.app.state.container.import_service.upload_and_inspect(filename, file.file)


@router.get("/{file_id}/preview")
def preview_file(
    request: Request,
    file_id: int,
    encoding: str | None = None,
    delimiter: str | None = None,
):
    return request.app.state.container.import_service.get_file_preview(
        file_id, encoding=encoding, delimiter=delimiter
    )


@router.post("/{file_id}/import")
def import_file(request: Request, file_id: int, payload: ExecuteImportRequest):
    summary = request.app.state.container.import_service.execute_import(
        file_id=file_id,
        column_mapping=payload.column_mapping,
        encoding=payload.encoding,
        delimiter=payload.delimiter,
        update_mode=payload.update_mode,
        default_rating=payload.default_rating,
        default_tags=payload.default_tags,
        reset_default_tags=payload.reset_default_tags,
    )
    return asdict(summary)


@router.delete("/{file_id}")
def delete_file(request: Request, file_id: int):
    request.app.state.container.import_service.delete_file(file_id)
    return {"deleted": True}
