from __future__ import annotations

from datetime import datetime
from typing import Literal

from app.schemas.common import APIModel


class AdminStats(APIModel):
    users: int
    projects: int
    sources: int
    documents: int
    debates: int
    jobs_queued: int
    jobs_running: int
    jobs_failed: int


class AdminUserItem(APIModel):
    id: str
    name: str
    email: str
    plan: Literal["free", "pro", "team"]
    status: Literal["active", "suspended"]
    project_count: int = 0
    created_at: datetime


class AdminUserUpdateRequest(APIModel):
    status: Literal["active", "suspended"] | None = None
    plan: Literal["free", "pro", "team"] | None = None


class AdminProjectItem(APIModel):
    id: str
    title: str
    owner_email: str
    source_count: int
    debate_count: int
    created_at: datetime


class AdminSourceItem(APIModel):
    id: str
    title: str
    year: int | None
    source_type: str
    project_title: str
    created_at: datetime


class AdminJobItem(APIModel):
    id: str
    type: str
    status: str
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None


class AdminAuditItem(APIModel):
    id: str
    actor_email: str | None
    action: str
    entity_type: str
    created_at: datetime


class AdminListResponse(APIModel):
    items: list
    total: int
