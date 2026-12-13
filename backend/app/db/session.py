from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.security import hash_password, new_id, utcnow
from app.db.base import Base
from app.db.models import User

logger = logging.getLogger(__name__)


def create_database(settings: Settings) -> tuple[Engine, sessionmaker[Session]]:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    connect_args = {"check_same_thread": False} if settings.is_sqlite else {}
    engine = create_engine(
        settings.database_url,
        connect_args=connect_args,
        pool_pre_ping=True,
        future=True,
    )

    if settings.is_sqlite:

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:  # type: ignore[no-untyped-def]
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys = ON")
            cursor.execute("PRAGMA journal_mode = WAL")
            cursor.execute("PRAGMA busy_timeout = 5000")
            cursor.close()

    SessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        class_=Session,
    )
    return engine, SessionLocal


def init_database(engine: Engine, settings: Settings) -> None:
    Base.metadata.create_all(bind=engine)
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
                    text,
                    chunk_id UNINDEXED,
                    project_id UNINDEXED,
                    source_id UNINDEXED
                )
                """
            )
        )
        connection.execute(
            text(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_sources_project_doi
                ON sources(project_id, doi)
                WHERE doi IS NOT NULL AND doi != ''
                """
            )
        )

    with sessionmaker(bind=engine, expire_on_commit=False)() as session:
        seed_accounts(session, settings)


def seed_accounts(session: Session, settings: Settings) -> None:
    admin = session.query(User).filter(User.email == settings.admin_email).one_or_none()
    if admin is None:
        session.add(
            User(
                id=new_id(),
                email=settings.admin_email,
                password_hash=hash_password(settings.admin_password),
                name="Administrator",
                role="admin",
                plan="team",
                status="active",
            )
        )
        logger.info("Created admin account %s", settings.admin_email)

    if settings.local_mode:
        local_email = "local@ai-researcher.local"
        local_user = session.query(User).filter(User.email == local_email).one_or_none()
        if local_user is None:
            session.add(
                User(
                    id=new_id(),
                    email=local_email,
                    password_hash=hash_password(new_id()),
                    name="Local Researcher",
                    role="admin",
                    plan="team",
                    status="active",
                )
            )
            logger.info("Created local desktop account")

    session.commit()


@contextmanager
def session_scope(SessionLocal: sessionmaker[Session]) -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def mark_stale_jobs(engine: Engine) -> None:
    """Recover work that was interrupted by a crash or restart."""
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE debate_runs SET status = 'queued' WHERE status = 'running'"
            )
        )
        connection.execute(text("UPDATE jobs SET status = 'queued' WHERE status = 'running'"))
