from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, File, Request, UploadFile
from fastapi.responses import FileResponse

router = APIRouter(prefix="/backup", tags=["backup"])


def _cleanup_file(path: Path) -> None:
    if path.exists():
        path.unlink(missing_ok=True)


@router.get("/download")
def download_backup(request: Request, background_tasks: BackgroundTasks):
    tmp_path = request.app.state.container.backup_service.create_sanitized_backup()
    background_tasks.add_task(_cleanup_file, tmp_path)
    stamp = datetime.now().strftime("%Y-%m-%d")
    return FileResponse(
        path=str(tmp_path),
        media_type="application/octet-stream",
        filename=f"customer_filter_backup_{stamp}.db",
    )


@router.post("/restore")
def restore_backup(request: Request, file: UploadFile = File(...)):
    return request.app.state.container.backup_service.restore_from_stream(file.file)
