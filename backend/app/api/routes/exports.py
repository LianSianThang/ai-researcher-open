from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.api.serializers import owned_project
from app.core.errors import bad_request
from app.db.models import DebateMessage, DebateRun, Source, User
from app.services.export.reports import export_report

router = APIRouter(tags=["exports"])


@router.get("/projects/{project_id}/export")
def export_project(
    project_id: str,
    format: str = Query(default="md", pattern="^(md|html|docx|bibtex)$"),
    debate_id: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Response:
    project = owned_project(session, user, project_id)
    sources = session.scalars(
        select(Source).where(Source.project_id == project.id).order_by(Source.created_at.asc())
    ).all()

    if debate_id:
        run = session.get(DebateRun, debate_id)
        if run is None or run.project_id != project.id or run.user_id != user.id:
            raise bad_request("Debate not found for this project")
        if run.status != "completed":
            raise bad_request("The selected debate has not completed yet")
    else:
        run = session.scalars(
            select(DebateRun)
            .where(DebateRun.project_id == project.id, DebateRun.status == "completed")
            .order_by(DebateRun.completed_at.desc())
            .limit(1)
        ).first()

    messages = (
        session.scalars(
            select(DebateMessage)
            .where(DebateMessage.run_id == run.id)
            .order_by(DebateMessage.round.asc(), DebateMessage.agent_index.asc())
        ).all()
        if run is not None
        else []
    )

    result = export_report(project, list(sources), run, list(messages), format)
    return Response(
        content=result.content,
        media_type=result.media_type,
        headers={"content-disposition": f'attachment; filename="{result.filename}"'},
    )
