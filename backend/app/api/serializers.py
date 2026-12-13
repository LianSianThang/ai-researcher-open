from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import not_found
from app.db.models import DebateMessage, DebateRun, Project, Source, User
from app.schemas.common import ProjectSettings
from app.schemas.debate import (
    DebateCitation,
    DebateMessageResponse,
    DebateRunResponse,
    DebateVerdict,
)
from app.schemas.projects import ProjectResponse
from app.schemas.sources import SourceResponse


def owned_project(session: Session, user: User, project_id: str) -> Project:
    project = session.get(Project, project_id)
    if project is None or project.user_id != user.id:
        raise not_found("Project not found")
    return project


def owned_source(session: Session, user: User, project_id: str, source_id: str) -> Source:
    source = session.get(Source, source_id)
    if source is None or source.project_id != project_id:
        raise not_found("Source not found")
    owned_project(session, user, project_id)
    return source


def owned_debate(session: Session, user: User, run_id: str) -> DebateRun:
    run = session.get(DebateRun, run_id)
    if run is None or run.user_id != user.id:
        raise not_found("Debate not found")
    return run


def project_counts(session: Session, project_id: str) -> tuple[int, int]:
    source_count = session.scalar(
        select(func.count(Source.id)).where(Source.project_id == project_id)
    )
    debate_count = session.scalar(
        select(func.count(DebateRun.id)).where(DebateRun.project_id == project_id)
    )
    return int(source_count or 0), int(debate_count or 0)


def project_response(session: Session, project: Project) -> ProjectResponse:
    source_count, debate_count = project_counts(session, project.id)
    settings = ProjectSettings.model_validate(project.settings or {})
    return ProjectResponse(
        id=project.id,
        title=project.title,
        research_question=project.research_question,
        subject=project.subject,
        citation_style=project.citation_style,
        output_genre=settings.output_genre,
        language=project.language,
        status=project.status,
        settings=settings,
        source_count=source_count,
        debate_count=debate_count,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


def source_response(
    session: Session,
    source: Source,
    *,
    has_full_text: bool = False,
    chunk_count: int = 0,
) -> SourceResponse:
    return SourceResponse(
        id=source.id,
        project_id=source.project_id,
        title=source.title,
        authors=source.authors or [],
        year=source.year,
        doi=source.doi,
        url=source.url,
        venue=source.venue,
        abstract=source.abstract,
        source_type=source.source_type,  # type: ignore[arg-type]
        provider=source.provider,
        cited_by_count=source.cited_by_count,
        has_full_text=has_full_text,
        chunk_count=chunk_count,
        created_at=source.created_at,
    )


def debate_message_response(message: DebateMessage) -> DebateMessageResponse:
    citations = [
        DebateCitation.model_validate(item) if isinstance(item, dict) else item
        for item in (message.citations or [])
    ]
    return DebateMessageResponse(
        id=message.id,
        round=message.round,
        agent_index=message.agent_index,
        role=message.role,
        content=message.content,
        citations=citations,
        created_at=message.created_at,
    )


def debate_response(run: DebateRun) -> DebateRunResponse:
    config = ProjectSettings.model_validate(run.config or {})
    verdict = DebateVerdict.model_validate(run.verdict) if run.verdict else None
    return DebateRunResponse(
        id=run.id,
        project_id=run.project_id,
        question=run.question,
        status=run.status,  # type: ignore[arg-type]
        config=config,
        verdict=verdict,
        error=run.error,
        created_at=run.created_at,
        started_at=run.started_at,
        completed_at=run.completed_at,
    )
