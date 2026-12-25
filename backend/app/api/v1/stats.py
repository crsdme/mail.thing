from fastapi import APIRouter, Request

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("")
def get_stats(request: Request):
    return request.app.state.container.stats_service.get_dashboard_stats()
