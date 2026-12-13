from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from app.schemas.common import APIModel, Author, ConfidenceLabel, SourceType


class SourceSearchRequest(APIModel):
    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=10, ge=5, le=50)
    providers: list[Literal["openalex", "crossref", "semantic_scholar", "arxiv"]] | None = None


class SearchWarning(APIModel):
    provider: str
    message: str


class SearchResultResponse(APIModel):
    title: str
    authors: list[Author] = Field(default_factory=list)
    year: int | None = None
    doi: str | None = None
    url: str | None = None
    venue: str | None = None
    abstract: str | None = None
    source_type: SourceType = "other"
    provider: str
    cited_by_count: int | None = None
    extra: dict = Field(default_factory=dict)


class SourceSearchResponse(APIModel):
    query: str
    results: list[SearchResultResponse]
    warnings: list[SearchWarning] = Field(default_factory=list)
    searched_at: datetime


class SourceListResponse(APIModel):
    items: list["SourceResponse"]
    total: int
    page: int
    limit: int


class SourceCreateRequest(APIModel):
    title: str = Field(min_length=1, max_length=500)
    authors: list[Author] = Field(default_factory=list, max_length=50)
    year: int | None = Field(default=None, ge=1000, le=2100)
    doi: str | None = Field(default=None, max_length=300)
    url: str | None = Field(default=None, max_length=1000)
    venue: str | None = Field(default=None, max_length=300)
    abstract: str | None = Field(default=None, max_length=20000)
    source_type: SourceType = "other"
    provider: str | None = Field(default=None, max_length=40)
    cited_by_count: int | None = None
    extra: dict = Field(default_factory=dict)


class SourceResponse(APIModel):
    id: str
    project_id: str
    title: str
    authors: list[Author] = Field(default_factory=list)
    year: int | None
    doi: str | None
    url: str | None
    venue: str | None
    abstract: str | None
    source_type: SourceType
    provider: str | None
    cited_by_count: int | None
    has_full_text: bool = False
    chunk_count: int = 0
    created_at: datetime


class IngestResponse(APIModel):
    document_id: str
    source_id: str
    page_count: int | None
    chunk_count: int
    embedding_model: str | None
    warnings: list[str] = Field(default_factory=list)


class ImportUrlRequest(APIModel):
    url: str = Field(min_length=8, max_length=2000)
    title: str | None = Field(default=None, max_length=500)


class ImportResponse(APIModel):
    source: "SourceResponse"
    ingest: IngestResponse


class AskRequest(APIModel):
    question: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=8, ge=3, le=20)
    source_ids: list[str] | None = Field(default=None, max_length=50)


class CitationRef(APIModel):
    marker: str
    source_id: str
    title: str
    reference: str
    page: int | None = None


class Passage(APIModel):
    source_id: str
    source_title: str
    page: int | None
    text: str
    score: float


class AskResponse(APIModel):
    answer: str
    mode: Literal["llm", "extractive"]
    citations: list[CitationRef] = Field(default_factory=list)
    passages: list[Passage] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    grounded: bool = True


class ClaimCreateRequest(APIModel):
    text: str = Field(min_length=1, max_length=2000)
    theme: str | None = Field(default=None, max_length=160)
    confidence: ConfidenceLabel | None = None


class ClaimResponse(APIModel):
    id: str
    project_id: str
    text: str
    theme: str | None
    confidence: ConfidenceLabel | None
    created_at: datetime


class EvidenceCreateRequest(APIModel):
    source_id: str
    chunk_id: str | None = None
    stance: Literal["supports", "opposes", "mixed", "context"]
    quote: str | None = Field(default=None, max_length=4000)
    weight: float = Field(default=1.0, ge=0, le=5)


class EvidenceResponse(APIModel):
    id: str
    claim_id: str
    source_id: str
    chunk_id: str | None
    stance: str
    quote: str | None
    weight: float
    created_at: datetime


SourceListResponse.model_rebuild()
ImportResponse.model_rebuild()
