from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from app.schemas.common import APIModel, OutputGenre, ProjectSettings, ProjectSettingsPatch


class ProjectCreateRequest(APIModel):
    title: str = Field(min_length=1, max_length=200)
    research_question: str | None = Field(default=None, max_length=4000)
    subject: str | None = Field(default=None, max_length=160)
    settings: ProjectSettingsPatch | None = None


class ProjectUpdateRequest(APIModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    research_question: str | None = Field(default=None, max_length=4000)
    subject: str | None = Field(default=None, max_length=160)
    status: Literal["active", "archived"] | None = None
    settings: ProjectSettingsPatch | None = None


class ProjectResponse(APIModel):
    id: str
    title: str
    research_question: str | None
    subject: str | None
    citation_style: str
    output_genre: OutputGenre
    language: str
    status: str
    settings: ProjectSettings
    source_count: int = 0
    debate_count: int = 0
    created_at: datetime
    updated_at: datetime


class ProjectListResponse(APIModel):
    items: list[ProjectResponse]
    total: int
