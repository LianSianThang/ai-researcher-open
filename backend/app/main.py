from __future__ import annotations

import asyncio
import logging
import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from app.admin.dashboard import render_admin_dashboard
from app.api.router import api_router
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.db.session import create_database, init_database, mark_stale_jobs

logger = logging.getLogger(__name__)

VERSION = "0.1.0"


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        response.headers.setdefault("x-content-type-options", "nosniff")
        response.headers.setdefault("x-frame-options", "DENY")
        response.headers.setdefault("referrer-policy", "no-referrer")
        response.headers.setdefault(
            "permissions-policy", "camera=(), microphone=(), geolocation=()"
        )
        return response


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings or get_settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        engine, session_factory = create_database(resolved)
        init_database(engine, resolved)
        mark_stale_jobs(engine)
        application.state.engine = engine
        application.state.session_factory = session_factory
        application.state.background_tasks = set()

        try:
            from app.api.routes.debates import schedule_queued_debate_jobs

            schedule_queued_debate_jobs(application)
        except Exception:  # noqa: BLE001 - recovery must never block startup
            logger.exception("Could not resume queued debate jobs")

        try:
            yield
        finally:
            tasks = [
                task
                for task in getattr(application.state, "background_tasks", set())
                if not task.done()
            ]
            for task in tasks:
                task.cancel()
            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)
            engine.dispose()

    application = FastAPI(
        title="AI Researcher API",
        version=VERSION,
        description="Local-first research assistant API (FastAPI + SQLite RAG).",
        lifespan=lifespan,
    )
    application.state.settings = resolved

    application.add_middleware(SecurityHeadersMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved.cors_origin_list,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": jsonable_encoder(exc.details),
                }
            },
        )

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=400,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "The request payload is invalid",
                    "details": jsonable_encoder(exc.errors()),
                }
            },
        )

    @application.get("/api/health", tags=["system"])
    def health() -> dict[str, Any]:
        return {"status": "ok", "version": VERSION, "localMode": resolved.local_mode}

    @application.get("/admin", include_in_schema=False, response_class=HTMLResponse)
    def admin_dashboard() -> HTMLResponse:
        nonce = secrets.token_urlsafe(18)
        response = HTMLResponse(render_admin_dashboard(nonce))
        response.headers["content-security-policy"] = (
            "default-src 'none'; "
            f"style-src 'nonce-{nonce}'; "
            f"script-src 'nonce-{nonce}'; "
            "connect-src 'self'; "
            "img-src 'self' data:; "
            "base-uri 'none'; "
            "form-action 'self'; "
            "frame-ancestors 'none'"
        )
        response.headers["cache-control"] = "no-store"
        response.headers["x-robots-tag"] = "noindex, nofollow"
        return response

    application.include_router(api_router, prefix="/api")
    return application


app = create_app()


if __name__ == "__main__":
    import uvicorn

    runtime_settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host=runtime_settings.host,
        port=runtime_settings.port,
        reload=runtime_settings.environment == "development",
    )
