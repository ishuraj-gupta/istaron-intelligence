from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api import auth, cases, ceir, investigations, providers, reports
from app.core.config import get_settings
from app.core.database import Base, engine
from app.core.security import SecurityHeadersMiddleware
import app.models  # noqa: F401

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("istaron.app")
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    settings.report_dir_path.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    description=settings.APP_DIVISION,
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

_cors_origins = settings.cors_origins_list
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=("*" not in _cors_origins),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    req_id = getattr(request.state, "request_id", None)
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "status_code": exc.status_code, "request_id": req_id},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    req_id = getattr(request.state, "request_id", None)
    logger.error("Unhandled error request_id=%s path=%s err_type=%s", req_id, request.url.path, type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "An internal server error occurred. Please try again or contact support with the request ID.",
            "status_code": 500,
            "request_id": req_id,
        },
    )


app.include_router(auth.router)
app.include_router(investigations.router)
app.include_router(reports.router)
app.include_router(providers.router)
app.include_router(ceir.router)
app.include_router(cases.router)


@app.get("/api/health")
def health_check():
    return {
        "status": "operational",
        "platform": settings.APP_NAME,
        "version": settings.APP_VERSION,
    }


# Serve built React SPA when frontend/dist exists (e.g. Render / Docker single-service deployment)
_FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if _FRONTEND_DIST.is_dir():
    _assets_dir = _FRONTEND_DIST / "assets"
    if _assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(_assets_dir)), name="assets")

    _dist_root = _FRONTEND_DIST.resolve()

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")
        if full_path:
            target = (_dist_root / full_path).resolve()
            if not target.is_relative_to(_dist_root):
                raise HTTPException(status_code=404, detail="Not found")
            if target.is_file():
                return FileResponse(str(target))
        return FileResponse(str(_dist_root / "index.html"))
