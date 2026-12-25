from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import address_books, backup, customers, domains, files, segments, sendpulse, stats
from app.core.config import settings
from app.core.container import Container, container as default_container
from app.domain.exceptions import AppError


def create_app(app_container: Container | None = None) -> FastAPI:
    app = FastAPI(title=settings.app_name, version="1.0.0")
    app.state.container = app_container or default_container

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(AppError)
    async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    @app.get("/health")
    def health():
        return {"status": "ok"}

    prefix = settings.api_prefix
    app.include_router(stats.router, prefix=prefix)
    app.include_router(files.router, prefix=prefix)
    app.include_router(customers.router, prefix=prefix)
    app.include_router(segments.router, prefix=prefix)
    app.include_router(address_books.router, prefix=prefix)
    app.include_router(domains.router, prefix=prefix)
    app.include_router(sendpulse.router, prefix=prefix)
    app.include_router(backup.router, prefix=prefix)

    return app


app = create_app()
