from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from app.schemas.common import Author
from app.schemas.sources import SearchResultResponse


class SearchProvider(Protocol):
    name: str

    async def search(self, query: str, limit: int) -> list[SearchResultResponse]: ...


@dataclass
class ProviderContext:
    contact_email: str | None = None
    semantic_scholar_api_key: str | None = None


def split_display_name(name: str) -> Author | None:
    cleaned = re.sub(r"\s+", " ", name or "").strip()
    if not cleaned:
        return None
    parts = cleaned.split(" ")
    if len(parts) == 1:
        return Author(family=cleaned)
    return Author(family=parts[-1], given=" ".join(parts[:-1]))


def normalize_doi(value: str | None) -> str | None:
    if not value:
        return None
    normalized = re.sub(r"^https?://doi\.org/", "", value.strip(), flags=re.IGNORECASE)
    normalized = re.sub(r"^doi:\s*", "", normalized, flags=re.IGNORECASE)
    return normalized or None


def strip_tags(value: str | None) -> str | None:
    if not value:
        return None
    text = re.sub(r"<[^>]+>", " ", value)
    text = (
        text.replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&amp;", "&")
        .replace("&quot;", '"')
        .replace("&#39;", "'")
    )
    text = re.sub(r"\s+", " ", text).strip()
    return text or None


def parse_year(value: Any) -> int | None:
    if isinstance(value, int) and 1000 <= value <= 2100:
        return value
    if isinstance(value, str):
        match = re.search(r"\b(1[5-9]\d{2}|20\d{2}|21\d{2})\b", value)
        if match:
            return int(match.group(1))
    return None


def map_source_type(value: str | None) -> str:
    normalized = (value or "").lower()
    if "journal" in normalized or normalized in {"article", "journal-article"}:
        return "journal_article"
    if "chapter" in normalized:
        return "book_chapter"
    if "book" in normalized:
        return "book"
    if "conference" in normalized or "proceedings" in normalized:
        return "conference_paper"
    if "preprint" in normalized or "posted-content" in normalized:
        return "preprint"
    if "report" in normalized:
        return "report"
    if "dissertation" in normalized or "thesis" in normalized:
        return "thesis"
    if "dataset" in normalized:
        return "dataset"
    if "web" in normalized:
        return "webpage"
    return "other"


async def get_json(
    client: httpx.AsyncClient,
    url: str,
    *,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> Any:
    response = await client.get(url, params=params, headers=headers)
    response.raise_for_status()
    return response.json()


def build_result(
    *,
    title: str,
    authors: list[Author],
    year: int | None,
    doi: str | None,
    url: str | None,
    venue: str | None,
    abstract: str | None,
    source_type: str,
    provider: str,
    cited_by_count: int | None = None,
    extra: dict[str, Any] | None = None,
) -> SearchResultResponse:
    return SearchResultResponse(
        title=re.sub(r"\s+", " ", title).strip() or "Untitled",
        authors=authors,
        year=year,
        doi=normalize_doi(doi),
        url=url or (f"https://doi.org/{normalize_doi(doi)}" if doi else None),
        venue=venue,
        abstract=abstract,
        source_type=source_type,  # type: ignore[arg-type]
        provider=provider,
        cited_by_count=cited_by_count,
        extra=extra or {},
    )
