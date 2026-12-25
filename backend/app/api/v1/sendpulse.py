from fastapi import APIRouter, Request

from app.api.schemas import (
    SendPulseConfigRequest,
    SendPulsePushRequest,
    SendPulseSyncRequest,
)

router = APIRouter(prefix="/sendpulse", tags=["sendpulse"])


@router.get("/config")
def get_sendpulse_config(request: Request):
    return request.app.state.container.sendpulse_service.get_config()


@router.post("/config")
def save_sendpulse_config(request: Request, payload: SendPulseConfigRequest):
    return request.app.state.container.sendpulse_service.save_config(
        payload.client_id, payload.client_secret
    )


@router.get("/books")
def list_sendpulse_books(request: Request):
    return {
        "items": request.app.state.container.sendpulse_service.list_remote_books()
    }


@router.post("/sync")
def sync_from_sendpulse(request: Request, payload: SendPulseSyncRequest):
    return request.app.state.container.sendpulse_service.start_sync_job(
        remote_book_id=payload.remote_book_id,
        update_mode=payload.update_mode,
        default_tags=payload.default_tags,
        reset_default_tags=payload.reset_default_tags,
    )


@router.post("/push")
def push_to_sendpulse(request: Request, payload: SendPulsePushRequest):
    return request.app.state.container.sendpulse_service.start_push_job(
        local_book_id=payload.local_book_id,
        remote_book_id=payload.remote_book_id,
        remote_book_name=payload.remote_book_name,
    )


@router.get("/jobs/latest")
def get_latest_sendpulse_job(request: Request):
    return {"job": request.app.state.container.sendpulse_service.get_latest_job()}


@router.get("/jobs/{job_id}")
def get_sendpulse_job(request: Request, job_id: str):
    return request.app.state.container.sendpulse_service.get_job(job_id)


@router.post("/jobs/{job_id}/cancel")
def cancel_sendpulse_job(request: Request, job_id: str):
    return request.app.state.container.sendpulse_service.cancel_job(job_id)
