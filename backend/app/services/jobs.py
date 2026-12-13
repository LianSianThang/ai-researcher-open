from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.models import DebateRun, Job, Project, User
from app.services.debate.orchestrator import run_debate
from app.services.embeddings.router import resolve_embedder
from app.services.llm.router import resolve_llm

logger = logging.getLogger(__name__)


async def execute_debate_job(
    *,
    job_id: str,
    settings: Settings,
    session_factory: sessionmaker[Session],
) -> None:
    session = session_factory()
    try:
        job = session.get(Job, job_id)
        if job is None or job.status not in {"queued", "running"}:
            return
        run = session.get(DebateRun, (job.payload or {}).get("runId"))
        user = session.get(User, job.user_id)
        project = session.get(Project, job.project_id) if job.project_id else None

        job.status = "running"
        job.started_at = datetime.now(timezone.utc)
        session.commit()

        if run is None or project is None or user is None:
            raise RuntimeError("Debate job is missing its run, project or user")

        config = run.config or {}
        llm = resolve_llm(
            session,
            settings,
            user,
            api_key_id=config.get("llm_api_key_id"),
            model=config.get("llm_model"),
        ).provider
        embedder = resolve_embedder(
            session,
            settings,
            user,
            api_key_id=config.get("llm_api_key_id"),
        )

        await run_debate(
            session,
            run=run,
            project=project,
            user=user,
            llm=llm,
            embedder=embedder,
        )

        job.status = "completed"
        job.result = {"runId": run.id, "status": run.status}
        job.completed_at = datetime.now(timezone.utc)
        session.commit()
    except Exception as exc:  # noqa: BLE001 - record failure for the UI
        logger.exception("Debate job %s failed", job_id)
        session.rollback()
        job = session.get(Job, job_id)
        if job is not None:
            job.status = "failed"
            job.error = str(exc)[:2000]
            job.completed_at = datetime.now(timezone.utc)
        run_id = (job.payload or {}).get("runId") if job else None
        run = session.get(DebateRun, run_id) if run_id else None
        if run is not None and run.status not in {"completed", "failed"}:
            run.status = "failed"
            run.error = str(exc)[:2000]
            run.completed_at = datetime.now(timezone.utc)
        session.commit()
    finally:
        session.close()


def recover_interrupted_jobs(session: Session) -> int:
    rows = session.scalars(select(Job).where(Job.status == "running")).all()
    for job in rows:
        job.status = "queued"
        job.started_at = None
    session.commit()
    return len(rows)
