from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, literal, select, text
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import Chunk, Document, Project, Source, User
from app.schemas.common import APIModel
from app.services.rag.retrieval import fts_query

router = APIRouter(tags=["library"])


class LibraryDocument(APIModel):
    id: str
    project_id: str
    project_title: str
    source_title: str
    filename: str | None
    page_count: int | None
    chunk_count: int
    created_at: datetime


class LibraryResponse(APIModel):
    items: list[LibraryDocument]
    total: int


class LibraryStats(APIModel):
    projects: int
    sources: int
    documents: int
    chunks: int


class RecallItem(APIModel):
    project_id: str
    project_title: str
    document_id: str
    filename: str | None
    page: int | None
    text: str
    score: float


class RecallResponse(APIModel):
    query: str
    items: list[RecallItem]


@router.get("/library", response_model=LibraryResponse)
def library(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> LibraryResponse:
    base = (
        select(
            Document,
            Project.title,
            Source.title,
            func.count(Chunk.id),
        )
        .join(Project, Project.id == Document.project_id)
        .join(Source, Source.id == Document.source_id)
        .outerjoin(Chunk, Chunk.document_id == Document.id)
        .where(Project.user_id == user.id)
        .group_by(Document.id)
        .order_by(Document.created_at.desc())
    )
    total = int(
        session.scalar(
            select(func.count(Document.id))
            .join(Project, Project.id == Document.project_id)
            .where(Project.user_id == user.id)
        )
        or 0
    )
    rows = session.execute(base.offset((page - 1) * limit).limit(limit)).all()
    return LibraryResponse(
        items=[
            LibraryDocument(
                id=document.id,
                project_id=document.project_id,
                project_title=project_title,
                source_title=source_title,
                filename=document.filename,
                page_count=document.page_count,
                chunk_count=int(chunk_count or 0),
                created_at=document.created_at,
            )
            for document, project_title, source_title, chunk_count in rows
        ],
        total=total,
    )


@router.get("/library/stats", response_model=LibraryStats)
def library_stats(
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> LibraryStats:
    project_ids = select(Project.id).where(Project.user_id == user.id)
    projects = int(
        session.scalar(select(func.count(Project.id)).where(Project.user_id == user.id)) or 0
    )
    sources = int(
        session.scalar(select(func.count(Source.id)).where(Source.project_id.in_(project_ids))) or 0
    )
    documents = int(
        session.scalar(
            select(func.count(Document.id)).where(Document.project_id.in_(project_ids))
        )
        or 0
    )
    chunks = int(
        session.scalar(select(func.count(Chunk.id)).where(Chunk.project_id.in_(project_ids))) or 0
    )
    return LibraryStats(projects=projects, sources=sources, documents=documents, chunks=chunks)


@router.get("/recall", response_model=RecallResponse)
def recall(
    q: str = Query(min_length=2, max_length=300),
    limit: int = Query(default=20, ge=1, le=50),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> RecallResponse:
    match = fts_query(q)
    rows = []
    if match:
        try:
            rows = session.execute(
                text(
                    """
                    SELECT p.id, p.title, d.id, d.filename, c.page, c.text,
                           bm25(chunks_fts) AS rank
                    FROM chunks_fts
                    JOIN chunks c ON c.id = chunks_fts.chunk_id
                    JOIN documents d ON d.id = c.document_id
                    JOIN projects p ON p.id = chunks_fts.project_id
                    WHERE chunks_fts MATCH :match AND p.user_id = :user_id
                    ORDER BY rank
                    LIMIT :limit
                    """
                ),
                {"match": match, "user_id": user.id, "limit": limit},
            ).all()
        except Exception:  # noqa: BLE001 - fall back to a LIKE scan
            rows = []

    if not rows:
        rows = session.execute(
            select(
                Project.id,
                Project.title,
                Document.id,
                Document.filename,
                Chunk.page,
                Chunk.text,
                literal(-1.0),
            )
            .join(Document, Document.project_id == Project.id)
            .join(Chunk, Chunk.document_id == Document.id)
            .where(Project.user_id == user.id, Chunk.text.ilike(f"%{q}%"))
            .limit(limit)
        ).all()

    items: list[RecallItem] = []
    for project_id, project_title, document_id, filename, page, content, rank in rows:
        normalized = 1.0 if float(rank) <= 0 else 1.0 / (1.0 + float(rank))
        items.append(
            RecallItem(
                project_id=project_id,
                project_title=project_title,
                document_id=document_id,
                filename=filename,
                page=page,
                text=content[:1600],
                score=round(normalized, 4),
            )
        )
    return RecallResponse(query=q, items=items)
