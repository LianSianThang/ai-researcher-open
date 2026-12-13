from __future__ import annotations

from datetime import datetime
from typing import Literal

from app.schemas.common import APIModel, ProjectSettings, ProjectSettingsPatch, VerdictLabel


class DebateCreateRequest(APIModel):
    question: str | None = None
    config: ProjectSettingsPatch | None = None


class DebateVerdict(APIModel):
    verdict: VerdictLabel
    confidence: float
    summary: str
    agreements: list[str] = []
    disagreements: list[str] = []
    evidence_gaps: list[str] = []
    dissent: str = ""
    what_would_change: list[str] = []


class DebateCitation(APIModel):
    marker: str
    source_id: str | None = None
    title: str | None = None
    reference: str | None = None
    page: int | None = None


class DebateMessageResponse(APIModel):
    id: str
    round: int
    agent_index: int
    role: str
    content: str
    citations: list[DebateCitation] = []
    created_at: datetime


class DebateRunResponse(APIModel):
    id: str
    project_id: str
    question: str
    status: Literal["queued", "running", "completed", "failed"]
    config: ProjectSettings
    verdict: DebateVerdict | None = None
    error: str | None = None
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None


class DebateCreateResponse(APIModel):
    run_id: str
    job_id: str
    status: str
    source_count: int
    warnings: list[str] = []


class DebateListItem(APIModel):
    id: str
    question: str
    status: str
    created_at: datetime
    completed_at: datetime | None = None


class DebateListResponse(APIModel):
    items: list[DebateListItem]
    total: int


class JobResponse(APIModel):
    id: str
    type: str
    status: str
    result: dict | None = None
    error: str | None = None
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None


class DebateDetailResponse(DebateRunResponse):
    messages: list[DebateMessageResponse] = []
    job: JobResponse | None = None
