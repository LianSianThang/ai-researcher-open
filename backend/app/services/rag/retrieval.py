from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db.models import Chunk, Source
from app.services.embeddings.types import EmbeddingProvider
from app.services.embeddings.types import from_vector_bytes


@dataclass
class RetrievedPassage:
    chunk: Chunk
    source: Source
    score: float


_FTS_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9'-]*")


def fts_query(question: str) -> str:
    tokens = [token for token in _FTS_TOKEN.findall(question) if len(token) > 1][:24]
    if not tokens:
        return ""
    return " OR ".join(f'"{token.replace(chr(34), "")}"' for token in tokens)


def _fts_search(
    session: Session,
    *,
    project_id: str,
    query: str,
    limit: int,
    source_ids: list[str] | None,
) -> list[tuple[str, float]]:
    match = fts_query(query)
    if not match:
        return []

    sql = (
        "SELECT chunk_id, bm25(chunks_fts) AS rank FROM chunks_fts "
        "WHERE chunks_fts MATCH :match AND project_id = :project_id "
    )
    params: dict = {"match": match, "project_id": project_id, "limit": limit}
    if source_ids:
        placeholders = ", ".join(f":source_{index}" for index in range(len(source_ids)))
        sql += f"AND source_id IN ({placeholders}) "
        params.update({f"source_{index}": value for index, value in enumerate(source_ids)})
    sql += "ORDER BY rank LIMIT :limit"

    try:
        rows = session.execute(text(sql), params).all()
    except Exception:  # noqa: BLE001 - malformed FTS should not break the endpoint
        return []
    # bm25 is negative and lower is better; invert so larger is better.
    return [(row[0], -float(row[1])) for row in rows]


def _vector_search(
    session: Session,
    *,
    project_id: str,
    query_vector: list[float],
    limit: int,
    source_ids: list[str] | None,
) -> list[tuple[str, float]]:
    stmt = (
        select(Chunk.id, Chunk.embedding)
        .where(Chunk.project_id == project_id, Chunk.embedding.is_not(None))
    )
    if source_ids:
        stmt = stmt.where(Chunk.source_id.in_(source_ids))
    rows = session.execute(stmt).all()
    if not rows:
        return []

    query = np.asarray(query_vector, dtype=np.float32)
    query_norm = float(np.linalg.norm(query)) or 1.0
    scored: list[tuple[str, float]] = []
    for chunk_id, blob in rows:
        if not blob:
            continue
        vector = np.frombuffer(blob, dtype=np.float32)
        if vector.shape != query.shape:
            continue
        denominator = (float(np.linalg.norm(vector)) or 1.0) * query_norm
        scored.append((chunk_id, float(np.dot(vector, query) / denominator)))

    scored.sort(key=lambda item: item[1], reverse=True)
    return scored[:limit]


def _reciprocal_rank_fusion(
    ranked_lists: list[list[tuple[str, float]]],
    limit: int,
) -> list[tuple[str, float]]:
    scores: dict[str, float] = {}
    for ranked in ranked_lists:
        for rank, (chunk_id, _) in enumerate(ranked, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (60 + rank)
    ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    if not ordered:
        return []
    top = ordered[0][1]
    return [(chunk_id, score / top) for chunk_id, score in ordered[:limit]]


def _lexical_like_search(
    session: Session,
    *,
    project_id: str,
    question: str,
    limit: int,
    source_ids: list[str] | None,
) -> list[tuple[str, float]]:
    tokens = [token for token in _FTS_TOKEN.findall(question) if len(token) > 2][:5]
    if not tokens:
        return []
    stmt = select(Chunk.id).where(Chunk.project_id == project_id)
    for token in tokens:
        stmt = stmt.where(Chunk.text.ilike(f"%{token}%"))
    if source_ids:
        stmt = stmt.where(Chunk.source_id.in_(source_ids))
    ids = session.scalars(stmt.limit(limit)).all()
    return [(chunk_id, 1.0 / (rank + 1)) for rank, chunk_id in enumerate(ids)]


async def retrieve_passages(
    session: Session,
    *,
    project_id: str,
    question: str,
    top_k: int = 8,
    embedder: EmbeddingProvider | None = None,
    source_ids: list[str] | None = None,
) -> list[RetrievedPassage]:
    candidate_limit = max(top_k * 4, 20)
    ranked_lists: list[list[tuple[str, float]]] = [
        _fts_search(
            session,
            project_id=project_id,
            query=question,
            limit=candidate_limit,
            source_ids=source_ids,
        )
    ]

    if embedder is not None:
        try:
            vectors = await embedder.embed([question])
            if vectors:
                ranked_lists.append(
                    _vector_search(
                        session,
                        project_id=project_id,
                        query_vector=vectors[0],
                        limit=candidate_limit,
                        source_ids=source_ids,
                    )
                )
        except Exception:  # noqa: BLE001 - lexical retrieval still works
            pass

    fused = _reciprocal_rank_fusion(ranked_lists, candidate_limit)
    if not fused:
        fused = _lexical_like_search(
            session,
            project_id=project_id,
            question=question,
            limit=candidate_limit,
            source_ids=source_ids,
        )

    if not fused:
        return []

    chunk_ids = [chunk_id for chunk_id, _ in fused]
    chunks = {
        chunk.id: chunk
        for chunk in session.scalars(select(Chunk).where(Chunk.id.in_(chunk_ids))).all()
    }
    source_ids_found = {chunk.source_id for chunk in chunks.values()}
    sources = {
        source.id: source
        for source in session.scalars(select(Source).where(Source.id.in_(source_ids_found))).all()
    }

    passages: list[RetrievedPassage] = []
    for chunk_id, score in fused:
        chunk = chunks.get(chunk_id)
        if chunk is None:
            continue
        source = sources.get(chunk.source_id)
        if source is None:
            continue
        passages.append(RetrievedPassage(chunk=chunk, source=source, score=score))
        if len(passages) >= top_k:
            break
    return passages
