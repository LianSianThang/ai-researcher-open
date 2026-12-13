from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import admin, auth, debates, exports, library, projects, sources

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(projects.router)
api_router.include_router(sources.router)
api_router.include_router(debates.router)
api_router.include_router(exports.router)
api_router.include_router(library.router)
api_router.include_router(admin.router)
