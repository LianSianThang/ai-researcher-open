from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, get_settings
from app.api.serializers import owned_project, owned_source, source_response
from app.core.config import Settings
from app.core.errors import AppError, bad_request, conflict, unprocessable
from app.core.net import safe_fetch
from app.db.models import Chunk, Document, Source, User
from app.schemas.common import APIModel
from app.schemas.sources import (
    AskRequest,
    AskResponse,
    ImportResponse,
    ImportUrlRequest,
    IngestResponse,
    SourceCreateRequest,
    SourceListResponse,
    SourceResponse,
    SourceSearchRequest,
    SourceSearchResponse,
)
from app.services.audit import audit
from app.services.embeddings.router import resolve_embedder
from app.services.llm.router import resolve_llm
from app.services.rag.answer import answer_question
from app.services.rag.chunking import chunk_pages, chunk_text
from app.services.rag.indexing import delete_document, ingest_document
from app.services.rag.parsing import extract_pdf, extract_web, sha256_bytes
from app.services.rag.retrieval import retrieve_passages
from app.services.search.aggregate import aggregate_search
from app.services.search.base import ProviderContext, split_display_name, parse_year

router = APIRouter(tags=["sources"])


class DocumentItem(APIModel):
    id: str
    source_id: str
    filename: str | None
    mime_type: str | None
    page_count: int | None
    chunk_count: int
    created_at: datetime


class DocumentListResponse(APIModel):
    items: list[DocumentItem]
    total: int


def normalize_doi(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = value.strip()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        if cleaned.lower().startswith(prefix):
            cleaned = cleaned[len(prefix) :].strip()
    return cleaned or None


def _source_with_stats(session: Session, source: Source) -> SourceResponse:
    counts = session.execute(
        select(func.count(Document.id), func.count(Chunk.id))
        .select_from(Document)
        .outerjoin(Chunk, Chunk.document_id == Document.id)
        .where(Document.source_id == source.id)
    ).one()
    document_count = int(counts[0] or 0)
    chunk_count = int(counts[1] or 0)
    return source_response(
        session,
        source,
        has_full_text=document_count > 0,
        chunk_count=chunk_count,
    )


@router.post("/projects/{project_id}/sources/search", response_model=SourceSearchResponse)
async def search_sources(
    project_id: str,
    body: SourceSearchRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SourceSearchResponse:
    owned_project(session, user, project_id)
    try:
        result = await aggregate_search(
            body.query,
            limit=body.limit,
            providers=body.providers,
            context=ProviderContext(
                contact_email=settings.contact_email,
                semantic_scholar_api_key=settings.semantic_scholar_api_key,
            ),
        )
    except AppError:
        raise
    except Exception as exc:  # noqa: BLE001 - surface a clean provider error
        raise bad_request(f"Search failed: {exc}") from exc
    return SourceSearchResponse(
        query=result.query,
        results=result.results,
        warnings=result.warnings,
        searched_at=result.searched_at,
    )


@router.get("/projects/{project_id}/sources", response_model=SourceListResponse)
def list_sources(
    project_id: str,
    q: str | None = Query(default=None, max_length=200),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=100),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> SourceListResponse:
    owned_project(session, user, project_id)
    conditions = [Source.project_id == project_id]
    if q:
        conditions.append(Source.title.ilike(f"%{q}%"))
    total = session.scalar(select(func.count(Source.id)).where(*conditions)) or 0
    rows = session.scalars(
        select(Source)
        .where(*conditions)
        .order_by(Source.created_at.asc())
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()
    return SourceListResponse(
        items=[_source_with_stats(session, source) for source in rows],
        total=int(total),
        page=page,
        limit=limit,
    )


@router.post(
    "/projects/{project_id}/sources",
    response_model=SourceResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_source(
    project_id: str,
    body: SourceCreateRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> SourceResponse:
    project = owned_project(session, user, project_id)
    doi = normalize_doi(body.doi)
    if doi and session.scalar(
        select(Source.id).where(Source.project_id == project.id, Source.doi == doi)
    ):
        raise conflict("This DOI is already in the project")

    source = Source(
        project_id=project.id,
        title=body.title.strip(),
        authors=[author.model_dump(exclude_none=True) for author in body.authors],
        year=body.year,
        doi=doi,
        url=body.url,
        venue=body.venue,
        abstract=body.abstract,
        source_type=body.source_type,
        provider=body.provider,
        cited_by_count=body.cited_by_count,
        extra=body.extra,
    )
    session.add(source)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise conflict("This source is already in the project") from exc
    audit(session, user.id, "source.create", "source", source.id, {"projectId": project.id})
    session.commit()
    return source_response(session, source)


@router.get("/projects/{project_id}/sources/{source_id}", response_model=SourceResponse)
def get_source(
    project_id: str,
    source_id: str,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> SourceResponse:
    source = owned_source(session, user, project_id, source_id)
    return _source_with_stats(session, source)


@router.delete("/projects/{project_id}/sources/{source_id}")
def delete_source(
    project_id: str,
    source_id: str,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> dict[str, bool]:
    source = owned_source(session, user, project_id, source_id)
    documents = session.scalars(select(Document).where(Document.source_id == source.id)).all()
    for document in documents:
        delete_document(session, document)
    audit(session, user.id, "source.delete", "source", source.id, {"projectId": project_id})
    session.delete(source)
    session.commit()
    return {"success": True}


def _decode_upload(data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1", errors="replace")


@router.post(
    "/projects/{project_id}/sources/import-url",
    response_model=ImportResponse,
    status_code=status.HTTP_201_CREATED,
)
async def import_url(
    project_id: str,
    body: ImportUrlRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ImportResponse:
    project = owned_project(session, user, project_id)
    data, content_type, final_url = await safe_fetch(
        body.url,
        max_bytes=settings.max_upload_bytes,
        allow_localhost=settings.local_mode,
    )
    lowered = (content_type or "").lower()
    if "pdf" in lowered or body.url.lower().endswith(".pdf"):
        pdf = extract_pdf(data)
        title = (body.title or final_url.rsplit("/", 1)[-1] or "Imported PDF").strip()[:500]
        authors: list[dict] = []
        year = None
        source_type = "other"
        chunks = [(chunk.page, chunk.text) for chunk in chunk_pages(pdf.pages)]
        page_count = pdf.page_count
        sha = sha256_bytes(data)
        mime_type = "application/pdf"
        extra = {"importedFromUrl": final_url}
    else:
        web = extract_web(_decode_upload(data), final_url)
        title = (body.title or web.title).strip()[:500]
        author = split_display_name(web.author or "")
        authors = [author.model_dump(exclude_none=True)] if author else []
        year = parse_year(web.published_at)
        source_type = "webpage"
        chunks = [(None, chunk) for chunk in chunk_text(web.text)]
        page_count = None
        sha = sha256_bytes(web.text.encode("utf-8"))
        mime_type = "text/html"
        extra = {"importedFromUrl": final_url}

    source = Source(
        project_id=project.id,
        title=title or "Imported source",
        authors=authors,
        year=year,
        url=final_url,
        source_type=source_type,
        provider="import",
        extra=extra,
    )
    session.add(source)
    session.flush()

    embedder = resolve_embedder(session, settings, user)
    ingest = await ingest_document(
        session,
        project_id=project.id,
        source_id=source.id,
        text_chunks=chunks,
        sha256=sha,
        embedder=embedder,
        filename=final_url.rsplit("/", 1)[-1][:300],
        mime_type=mime_type,
        page_count=page_count,
    )
    audit(session, user.id, "source.import_url", "source", source.id, {"projectId": project.id})
    session.commit()
    return ImportResponse(
        source=_source_with_stats(session, source),
        ingest=IngestResponse(
            document_id=ingest.document_id,
            source_id=source.id,
            page_count=ingest.page_count,
            chunk_count=ingest.chunk_count,
            embedding_model=ingest.embedding_model,
            warnings=ingest.warnings,
        ),
    )


@router.post(
    "/projects/{project_id}/sources/upload",
    response_model=ImportResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_source(
    project_id: str,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ImportResponse:
    project = owned_project(session, user, project_id)
    data = await file.read()
    if len(data) > settings.max_upload_bytes:
        raise AppError(413, "TOO_LARGE", "File is larger than the allowed upload size")
    if not data:
        raise unprocessable("The uploaded file is empty")

    filename = (file.filename or "upload.pdf")[:300]
    if not filename.lower().endswith(".pdf") and "pdf" not in (file.content_type or "").lower():
        raise bad_request("Only PDF uploads are supported. Use import-url for web pages.")

    pdf = extract_pdf(data)
    chunks = [(chunk.page, chunk.text) for chunk in chunk_pages(pdf.pages)]
    source = Source(
        project_id=project.id,
        title=(title or filename.rsplit(".", 1)[0] or "Uploaded PDF").strip()[:500],
        authors=[],
        year=None,
        source_type="other",
        provider="upload",
        extra={"filename": filename},
    )
    session.add(source)
    session.flush()

    embedder = resolve_embedder(session, settings, user)
    ingest = await ingest_document(
        session,
        project_id=project.id,
        source_id=source.id,
        text_chunks=chunks,
        sha256=sha256_bytes(data),
        embedder=embedder,
        filename=filename,
        mime_type="application/pdf",
        page_count=pdf.page_count,
    )
    audit(session, user.id, "source.upload", "source", source.id, {"projectId": project.id})
    session.commit()
    return ImportResponse(
        source=_source_with_stats(session, source),
        ingest=IngestResponse(
            document_id=ingest.document_id,
            source_id=source.id,
            page_count=ingest.page_count,
            chunk_count=ingest.chunk_count,
            embedding_model=ingest.embedding_model,
            warnings=ingest.warnings,
        ),
    )


@router.get("/projects/{project_id}/documents", response_model=DocumentListResponse)
def list_documents(
    project_id: str,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> DocumentListResponse:
    owned_project(session, user, project_id)
    rows = session.execute(
        select(Document, func.count(Chunk.id))
        .outerjoin(Chunk, Chunk.document_id == Document.id)
        .where(Document.project_id == project_id)
        .group_by(Document.id)
        .order_by(Document.created_at.desc())
    ).all()
    return DocumentListResponse(
        items=[
            DocumentItem(
                id=document.id,
                source_id=document.source_id,
                filename=document.filename,
                mime_type=document.mime_type,
                page_count=document.page_count,
                chunk_count=int(chunk_count or 0),
                created_at=document.created_at,
            )
            for document, chunk_count in rows
        ],
        total=len(rows),
    )


@router.delete("/projects/{project_id}/documents/{document_id}")
def remove_document(
    project_id: str,
    document_id: str,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> dict[str, bool]:
    owned_project(session, user, project_id)
    document = session.get(Document, document_id)
    if document is None or document.project_id != project_id:
        raise bad_request("Document not found")
    delete_document(session, document)
    audit(session, user.id, "document.delete", "document", document_id, {"projectId": project_id})
    session.commit()
    return {"success": True}


@router.post("/projects/{project_id}/ask", response_model=AskResponse)
async def ask_project(
    project_id: str,
    body: AskRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AskResponse:
    project = owned_project(session, user, project_id)
    embedder = resolve_embedder(session, settings, user)
    llm = None
    warnings: list[str] = []
    try:
        llm = resolve_llm(session, settings, user).provider
    except AppError as exc:
        if exc.status_code != 402:
            raise
        warnings.append(
            "No language model is configured, so this answer quotes the strongest passages."
        )

    passages = await retrieve_passages(
        session,
        project_id=project.id,
        question=body.question,
        top_k=body.top_k,
        embedder=embedder,
        source_ids=body.source_ids,
    )
    result = await answer_question(
        session,
        project_id=project.id,
        question=body.question,
        passages=passages,
        llm=llm,
        output_genre=project.output_genre,
    )
    response = result.response
    if warnings:
        response.warnings = [*warnings, *response.warnings]
    return response
