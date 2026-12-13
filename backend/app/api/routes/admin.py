from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, require_admin
from app.core.errors import bad_request, not_found
from app.db.models import AuditLog, DebateRun, Document, Job, Project, Source, User
from app.schemas.admin import (
    AdminAuditItem,
    AdminJobItem,
    AdminListResponse,
    AdminProjectItem,
    AdminSourceItem,
    AdminStats,
    AdminUserItem,
    AdminUserUpdateRequest,
)
from app.services.audit import audit

router = APIRouter(tags=["admin"])


@router.get("/admin/stats", response_model=AdminStats)
def stats(
    _: User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> AdminStats:
    def count(model) -> int:  # type: ignore[no-untyped-def]
        return int(session.scalar(select(func.count(model.id))) or 0)

    def job_count(status: str) -> int:
        return int(
            session.scalar(select(func.count(Job.id)).where(Job.status == status)) or 0
        )

    return AdminStats(
        users=count(User),
        projects=count(Project),
        sources=count(Source),
        documents=count(Document),
        debates=count(DebateRun),
        jobs_queued=job_count("queued"),
        jobs_running=job_count("running"),
        jobs_failed=job_count("failed"),
    )


@router.get("/admin/users", response_model=AdminListResponse)
def users(
    q: str | None = Query(default=None, max_length=200),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=25, ge=1, le=100),
    _: User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> AdminListResponse:
    conditions = []
    if q:
        conditions.append(User.email.ilike(f"%{q}%") | User.name.ilike(f"%{q}%"))
    total = int(session.scalar(select(func.count(User.id)).where(*conditions)) or 0)
    rows = session.execute(
        select(User, func.count(Project.id))
        .outerjoin(Project, Project.user_id == User.id)
        .where(*conditions)
        .group_by(User.id)
        .order_by(User.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()
    return AdminListResponse(
        items=[
            AdminUserItem(
                id=user.id,
                name=user.name,
                email=user.email,
                plan=user.plan,  # type: ignore[arg-type]
                status=user.status,  # type: ignore[arg-type]
                project_count=int(project_count or 0),
                created_at=user.created_at,
            )
            for user, project_count in rows
        ],
        total=total,
    )


@router.patch("/admin/users/{user_id}")
def update_user(
    user_id: str,
    body: AdminUserUpdateRequest,
    admin: User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> dict[str, bool]:
    user = session.get(User, user_id)
    if user is None:
        raise not_found("User not found")
    if user.id == admin.id and body.status == "suspended":
        raise bad_request("You cannot suspend your own account")
    if body.status is not None:
        user.status = body.status
    if body.plan is not None:
        user.plan = body.plan
    audit(session, admin.id, "admin.user_update", "user", user.id, body.model_dump(exclude_none=True))
    session.commit()
    return {"success": True}


@router.get("/admin/projects", response_model=AdminListResponse)
def projects(
    q: str | None = Query(default=None, max_length=200),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=25, ge=1, le=100),
    _: User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> AdminListResponse:
    conditions = []
    if q:
        conditions.append(Project.title.ilike(f"%{q}%"))
    total = int(session.scalar(select(func.count(Project.id)).where(*conditions)) or 0)
    source_count = (
        select(func.count(Source.id))
        .where(Source.project_id == Project.id)
        .correlate(Project)
        .scalar_subquery()
    )
    debate_count = (
        select(func.count(DebateRun.id))
        .where(DebateRun.project_id == Project.id)
        .correlate(Project)
        .scalar_subquery()
    )
    rows = session.execute(
        select(Project, User.email, source_count, debate_count)
        .join(User, User.id == Project.user_id)
        .where(*conditions)
        .order_by(Project.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()
    return AdminListResponse(
        items=[
            AdminProjectItem(
                id=project.id,
                title=project.title,
                owner_email=email,
                source_count=int(sources or 0),
                debate_count=int(debates or 0),
                created_at=project.created_at,
            )
            for project, email, sources, debates in rows
        ],
        total=total,
    )


@router.get("/admin/sources", response_model=AdminListResponse)
def sources(
    q: str | None = Query(default=None, max_length=200),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=25, ge=1, le=100),
    _: User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> AdminListResponse:
    conditions = []
    if q:
        conditions.append(Source.title.ilike(f"%{q}%"))
    total = int(session.scalar(select(func.count(Source.id)).where(*conditions)) or 0)
    rows = session.execute(
        select(Source, Project.title)
        .join(Project, Project.id == Source.project_id)
        .where(*conditions)
        .order_by(Source.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()
    return AdminListResponse(
        items=[
            AdminSourceItem(
                id=source.id,
                title=source.title,
                year=source.year,
                source_type=source.source_type,
                project_title=project_title,
                created_at=source.created_at,
            )
            for source, project_title in rows
        ],
        total=total,
    )


@router.get("/admin/jobs", response_model=AdminListResponse)
def jobs(
    _: User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> AdminListResponse:
    rows = session.scalars(select(Job).order_by(Job.created_at.desc()).limit(100)).all()
    return AdminListResponse(
        items=[
            AdminJobItem(
                id=job.id,
                type=job.type,
                status=job.status,
                created_at=job.created_at,
                started_at=job.started_at,
                completed_at=job.completed_at,
            )
            for job in rows
        ],
        total=len(rows),
    )


@router.get("/admin/audit", response_model=AdminListResponse)
def audit_log(
    _: User = Depends(require_admin),
    session: Session = Depends(get_db),
) -> AdminListResponse:
    rows = session.execute(
        select(AuditLog, User.email)
        .outerjoin(User, User.id == AuditLog.actor_id)
        .order_by(AuditLog.created_at.desc())
        .limit(100)
    ).all()
    return AdminListResponse(
        items=[
            AdminAuditItem(
                id=entry.id,
                actor_email=email,
                action=entry.action,
                entity_type=entry.entity_type,
                created_at=entry.created_at,
            )
            for entry, email in rows
        ],
        total=len(rows),
    )
