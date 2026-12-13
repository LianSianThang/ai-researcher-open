from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.api.serializers import owned_project, project_response
from app.db.models import Chunk, Job, Project, User
from app.schemas.common import ProjectSettings
from app.schemas.projects import (
    ProjectCreateRequest,
    ProjectListResponse,
    ProjectResponse,
    ProjectUpdateRequest,
)
from app.services.audit import audit

router = APIRouter(tags=["projects"])


@router.get("/projects", response_model=ProjectListResponse)
def list_projects(
    q: str | None = Query(default=None, max_length=200),
    status_filter: str = Query(default="all", alias="status", pattern="^(active|archived|all)$"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> ProjectListResponse:
    conditions = [Project.user_id == user.id]
    if status_filter != "all":
        conditions.append(Project.status == status_filter)
    if q:
        conditions.append(Project.title.ilike(f"%{q}%"))

    total = session.scalar(select(func.count(Project.id)).where(*conditions)) or 0
    rows = session.scalars(
        select(Project)
        .where(*conditions)
        .order_by(Project.updated_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()
    return ProjectListResponse(
        items=[project_response(session, project) for project in rows],
        total=int(total),
    )


@router.post("/projects", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    body: ProjectCreateRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> ProjectResponse:
    patch = (
        body.settings.model_dump(exclude_none=True) if body.settings is not None else {}
    )
    settings = ProjectSettings.model_validate({**patch})
    project = Project(
        user_id=user.id,
        title=body.title.strip(),
        research_question=body.research_question,
        subject=body.subject,
        citation_style=settings.citation_style,
        output_genre=settings.output_genre,
        language=settings.language,
        status="active",
        settings=settings.model_dump(),
    )
    session.add(project)
    session.flush()
    audit(session, user.id, "project.create", "project", project.id, {"title": project.title})
    session.commit()
    return project_response(session, project)


@router.get("/projects/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: str,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> ProjectResponse:
    return project_response(session, owned_project(session, user, project_id))


@router.patch("/projects/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: str,
    body: ProjectUpdateRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> ProjectResponse:
    project = owned_project(session, user, project_id)
    patch = (
        body.settings.model_dump(exclude_none=True) if body.settings is not None else {}
    )
    settings = ProjectSettings.model_validate({**(project.settings or {}), **patch})

    if body.title is not None:
        project.title = body.title.strip()
    if body.research_question is not None:
        project.research_question = body.research_question
    if body.subject is not None:
        project.subject = body.subject
    if body.status is not None:
        project.status = body.status
    project.citation_style = settings.citation_style
    project.output_genre = settings.output_genre
    project.language = settings.language
    project.settings = settings.model_dump()

    audit(session, user.id, "project.update", "project", project.id)
    session.commit()
    return project_response(session, project)


@router.delete("/projects/{project_id}")
def delete_project(
    project_id: str,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> dict[str, bool]:
    project = owned_project(session, user, project_id)
    chunk_ids = session.scalars(
        select(Chunk.id).where(Chunk.project_id == project.id)
    ).all()
    for chunk_id in chunk_ids:
        session.execute(text("DELETE FROM chunks_fts WHERE chunk_id = :chunk_id"), {"chunk_id": chunk_id})
    session.query(Job).filter(Job.project_id == project.id).delete(synchronize_session=False)
    audit(session, user.id, "project.delete", "project", project.id)
    session.delete(project)
    session.commit()
    return {"success": True}
