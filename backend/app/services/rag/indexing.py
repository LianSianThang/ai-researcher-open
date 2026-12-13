from __future__ import annotations

import logging
from dataclasses import dataclass, field

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.security import new_id
from app.db.models import Chunk, Document
from app.services.embeddings.hash import HashEmbeddingProvider
from app.services.embeddings.types import EmbeddingProvider, to_vector_bytes
from app.services.rag.chunking import estimate_tokens

logger = logging.getLogger(__name__)

EMBED_BATCH_SIZE = 32


@dataclass
class IngestResult:
    document_id: str
    chunk_count: int
    page_count: int | None
    embedding_model: str | None
    warnings: list[str] = field(default_factory=list)
    deduplicated: bool = False


async def _embed_chunks(
    chunks: list[Chunk],
    embedder: EmbeddingProvider | None,
    warnings: list[str],
) -> str | None:
    if embedder is None:
        return None
    try:
        for offset in range(0, len(chunks), EMBED_BATCH_SIZE):
            batch = chunks[offset : offset + EMBED_BATCH_SIZE]
            vectors = await embedder.embed([chunk.text for chunk in batch])
            for chunk, vector in zip(batch, vectors):
                chunk.embedding = to_vector_bytes(vector)
                chunk.embedding_dim = len(vector)
                chunk.embedding_model = embedder.model
        return embedder.model
    except Exception as exc:  # noqa: BLE001 - degrade gracefully, FTS still works
        logger.warning("Embedding failed, falling back to offline vectors: %s", exc)
        warnings.append(
            "The embedding provider failed, so offline vectors were used. "
            "Keyword search is unaffected."
        )
        for chunk in chunks:
            chunk.embedding = None
            chunk.embedding_model = None
            chunk.embedding_dim = None
        fallback = HashEmbeddingProvider()
        for offset in range(0, len(chunks), EMBED_BATCH_SIZE):
            batch = chunks[offset : offset + EMBED_BATCH_SIZE]
            vectors = await fallback.embed([chunk.text for chunk in batch])
            for chunk, vector in zip(batch, vectors):
                chunk.embedding = to_vector_bytes(vector)
                chunk.embedding_dim = len(vector)
                chunk.embedding_model = fallback.model
        return fallback.model


async def ingest_document(
    session: Session,
    *,
    project_id: str,
    source_id: str,
    text_chunks: list[tuple[int | None, str]],
    sha256: str,
    embedder: EmbeddingProvider | None,
    filename: str | None = None,
    mime_type: str | None = None,
    page_count: int | None = None,
) -> IngestResult:
    existing = session.scalar(
        select(Document).where(Document.project_id == project_id, Document.sha256 == sha256)
    )
    if existing is not None:
        count = session.scalar(
            select(func.count(Chunk.id)).where(Chunk.document_id == existing.id)
        )
        return IngestResult(
            document_id=existing.id,
            chunk_count=int(count or 0),
            page_count=existing.page_count,
            embedding_model=None,
            warnings=["This file was already ingested for the project."],
            deduplicated=True,
        )

    if not text_chunks:
        from app.core.errors import unprocessable

        raise unprocessable("No readable text was found in this source")

    document = Document(
        id=new_id(),
        project_id=project_id,
        source_id=source_id,
        filename=filename,
        mime_type=mime_type,
        sha256=sha256,
        page_count=page_count,
        text="\n\n".join(content for _, content in text_chunks),
    )
    session.add(document)
    session.flush()

    chunks: list[Chunk] = []
    for index, (page, content) in enumerate(text_chunks):
        chunk = Chunk(
            id=new_id(),
            document_id=document.id,
            source_id=source_id,
            project_id=project_id,
            page=page,
            chunk_index=index,
            text=content,
            token_count=estimate_tokens(content),
        )
        chunks.append(chunk)
        session.add(chunk)

    warnings: list[str] = []
    embedding_model = await _embed_chunks(chunks, embedder, warnings)

    session.flush()

    for chunk in chunks:
        session.execute(
            text(
                "INSERT INTO chunks_fts (text, chunk_id, project_id, source_id) "
                "VALUES (:text, :chunk_id, :project_id, :source_id)"
            ),
            {
                "text": chunk.text,
                "chunk_id": chunk.id,
                "project_id": project_id,
                "source_id": source_id,
            },
        )

    return IngestResult(
        document_id=document.id,
        chunk_count=len(chunks),
        page_count=page_count,
        embedding_model=embedding_model,
        warnings=warnings,
    )


def delete_document(session: Session, document: Document) -> None:
    chunk_ids = session.scalars(select(Chunk.id).where(Chunk.document_id == document.id)).all()
    for chunk_id in chunk_ids:
        session.execute(text("DELETE FROM chunks_fts WHERE chunk_id = :chunk_id"), {"chunk_id": chunk_id})
    session.delete(document)
