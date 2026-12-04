import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from app.api.routes import auth, companies, dashboard, internal, questions, reviews, tags
from app.core.config import get_settings, require_production_secrets
from app.core.database import init_db
from app.services.errors import AppError
from app.services.scheduler import shutdown_scheduler, start_scheduler

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    scheduler = start_scheduler() if get_settings().scheduler_enabled else None
    yield
    if scheduler is not None:
        shutdown_scheduler(scheduler)


def create_app() -> FastAPI:
    settings = get_settings()
    require_production_secrets(settings)
    docs = (
        {}
        if settings.expose_api_docs
        else {"docs_url": None, "redoc_url": None, "openapi_url": None}
    )
    app = FastAPI(title="DSA Prep Tracker", lifespan=lifespan, **docs)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    for module in (auth, questions, tags, companies, reviews, dashboard, internal):
        app.include_router(module.router, prefix="/api")

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    _mount_frontend(app)
    return app


def _mount_frontend(app: FastAPI) -> None:
    configured = os.getenv("STATIC_DIR")
    static_dir = Path(configured).expanduser() if configured else Path(__file__).resolve().parents[1] / "static"
    static_dir = static_dir.resolve()
    index = static_dir / "index.html"
    if not index.is_file():
        return

    @app.get("/", include_in_schema=False)
    def frontend_root() -> FileResponse:
        return FileResponse(index)

    @app.get("/{full_path:path}", include_in_schema=False, response_model=None)
    def frontend_spa(full_path: str) -> FileResponse | JSONResponse:
        if full_path == "api" or full_path.startswith("api/"):
            return JSONResponse(status_code=404, content={"detail": "Not found"})
        candidate = (static_dir / full_path).resolve()
        if static_dir not in candidate.parents and candidate != static_dir:
            return JSONResponse(status_code=404, content={"detail": "Not found"})
        if candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(index)


app = create_app()
