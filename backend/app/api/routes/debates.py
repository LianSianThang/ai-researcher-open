from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, get_settings
from app.api.serializers import debate_message_response, debate_response, owned_debate, owned_project
from app.core.config import Settings
from app.core.errors import not_found
from app.db.models import DebateMessage, DebateRun, Job, Source, User
from app.schemas.common import ProjectSettings
from app.schemas.debate import (
    DebateCreateRequest,
    DebateCreateResponse,
    DebateDetailResponse,
    DebateListItem,
    DebateListResponse,
    JobResponse,
)
from app.services.audit import audit
from app.services.jobs import execute_debate_job
from app.services.llm.router import resolve_llm

logger = logging.getLogger(__name__)
router = APIRouter(tags=["debates"])


def schedule_debate_job(app, job_id: str) -> None:  # type: ignore[no-untyped-def]
    tasks: set[asyncio.Task] = app.state.background_tasks
    task = asyncio.get_running_loop().create_task(
        execute_debate_job(
            job_id=job_id,
            settings=app.state.settings,
            session_factory=app.state.session_factory,
        )
    )
    tasks.add(task)

    def _done(completed: asyncio.Task) -> None:
        tasks.discard(completed)
        if completed.cancelled():
            return
        error = completed.exception()
        if error is not None:
            logger.error("Debate job %s crashed: %s", job_id, error)

    task.add_done_callback(_done)


def schedule_queued_debate_jobs(app, limit: int = 10) -> int:  # type: ignore[no-untyped-def]
    session = app.state.session_factory()
    try:
        jobs = session.scalars(
            select(Job)
            .where(Job.type == "debate", Job.status == "queued")
            .order_by(Job.created_at.asc())
            .limit(limit)
        ).all()
        job_ids = [job.id for job in jobs]
    finally:
        session.close()
    for job_id in job_ids:
        schedule_debate_job(app, job_id)
    return len(job_ids)


@router.post(
    "/projects/{project_id}/debates",
    response_model=DebateCreateResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def create_debate(
    project_id: str,
    body: DebateCreateRequest,
    request: Request,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> DebateCreateResponse:
    project = owned_project(session, user, project_id)
    patch = body.config.model_dump(exclude_none=True) if body.config is not None else {}
    merged = ProjectSettings.model_validate({**(project.settings or {}), **patch})

    source_count = int(
        session.scalar(select(func.count(Source.id)).where(Source.project_id == project.id)) or 0
    )
    warnings: list[str] = []
    if source_count < merged.min_sources:
        warnings.append(
            f"This debate is configured for at least {merged.min_sources} sources; "
            f"the project currently has {source_count}."
        )

    # Fail before creating a job when no usable model is configured.
    resolve_llm(session, settings, user, api_key_id=merged.llm_api_key_id, model=merged.llm_model)

    question = (body.question or project.research_question or project.title).strip()
    run = DebateRun(
        project_id=project.id,
        user_id=user.id,
        question=question,
        status="queued",
        config=merged.model_dump(),
    )
    session.add(run)
    session.flush()
    job = Job(
        user_id=user.id,
        project_id=project.id,
        type="debate",
        status="queued",
        payload={"runId": run.id},
    )
    session.add(job)
    session.flush()
    audit(session, user.id, "debate.create", "debate", run.id, {"projectId": project.id})
    session.commit()

    schedule_debate_job(request.app, job.id)
    return DebateCreateResponse(
        run_id=run.id,
        job_id=job.id,
        status="queued",
        source_count=source_count,
        warnings=warnings,
    )


@router.get("/projects/{project_id}/debates", response_model=DebateListResponse)
def list_debates(
    project_id: str,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> DebateListResponse:
    project = owned_project(session, user, project_id)
    total = int(
        session.scalar(
            select(func.count(DebateRun.id)).where(DebateRun.project_id == project.id)
        )
        or 0
    )
    rows = session.scalars(
        select(DebateRun)
        .where(DebateRun.project_id == project.id)
        .order_by(DebateRun.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()
    return DebateListResponse(
        items=[
            DebateListItem(
                id=run.id,
                question=run.question,
                status=run.status,
                created_at=run.created_at,
                completed_at=run.completed_at,
            )
            for run in rows
        ],
        total=total,
    )


@router.get("/debates/{run_id}", response_model=DebateDetailResponse)
def get_debate(
    run_id: str,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> DebateDetailResponse:
    run = owned_debate(session, user, run_id)
    messages = session.scalars(
        select(DebateMessage)
        .where(DebateMessage.run_id == run.id)
        .order_by(DebateMessage.round.asc(), DebateMessage.agent_index.asc())
    ).all()
    job = next(
        (
            candidate
            for candidate in session.scalars(
                select(Job)
                .where(Job.type == "debate", Job.user_id == user.id)
                .order_by(Job.created_at.desc())
            ).all()
            if (candidate.payload or {}).get("runId") == run.id
        ),
        None,
    )
    base = debate_response(run)
    return DebateDetailResponse(
        **base.model_dump(),
        messages=[debate_message_response(message) for message in messages],
        job=(
            JobResponse(
                id=job.id,
                type=job.type,
                status=job.status,
                result=job.result,
                error=job.error,
                created_at=job.created_at,
                started_at=job.started_at,
                completed_at=job.completed_at,
            )
            if job is not None
            else None
        ),
    )


@router.delete("/debates/{run_id}")
def delete_debate(
    run_id: str,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> dict[str, bool]:
    run = owned_debate(session, user, run_id)
    jobs = session.scalars(select(Job).where(Job.type == "debate")).all()
    for job in jobs:
        if (job.payload or {}).get("runId") == run.id:
            session.delete(job)
    audit(session, user.id, "debate.delete", "debate", run.id)
    session.delete(run)
    session.commit()
    return {"success": True}


@router.get("/jobs/{job_id}", response_model=JobResponse)
def get_job(
    job_id: str,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> JobResponse:
    job = session.get(Job, job_id)
    if job is None or job.user_id != user.id:
        raise not_found("Job not found")
    return JobResponse(
        id=job.id,
        type=job.type,
        status=job.status,
        result=job.result,
        error=job.error,
        created_at=job.created_at,
        started_at=job.started_at,
        completed_at=job.completed_at,
    )
