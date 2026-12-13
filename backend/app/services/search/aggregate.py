from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.schemas.sources import SearchResultResponse, SearchWarning
from app.services.search.arxiv import ArxivProvider
from app.services.search.base import ProviderContext, SearchProvider
from app.services.search.crossref import CrossrefProvider
from app.services.search.openalex import OpenAlexProvider
from app.services.search.semantic_scholar import SemanticScholarProvider


@dataclass
class AggregateResult:
    query: str
    results: list[SearchResultResponse]
    warnings: list[SearchWarning] = field(default_factory=list)
    searched_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


def _title_key(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", value.lower())).strip()


def _merge(existing: SearchResultResponse, incoming: SearchResultResponse) -> SearchResultResponse:
    return SearchResultResponse(
        title=existing.title or incoming.title,
        authors=incoming.authors if len(incoming.authors) > len(existing.authors) else existing.authors,
        year=existing.year or incoming.year,
        doi=existing.doi or incoming.doi,
        url=existing.url or incoming.url,
        venue=existing.venue or incoming.venue,
        abstract=existing.abstract or incoming.abstract,
        source_type=(
            incoming.source_type
            if existing.source_type == "other"
            else existing.source_type
        ),
        provider=existing.provider,
        cited_by_count=max(existing.cited_by_count or 0, incoming.cited_by_count or 0) or None,
        extra={**incoming.extra, **existing.extra},
    )


async def aggregate_search(
    query: str,
    *,
    limit: int = 10,
    providers: list[str] | None = None,
    context: ProviderContext | None = None,
) -> AggregateResult:
    limit = min(50, max(5, limit))
    per_provider = min(50, max(limit * 2, 10))
    context = context or ProviderContext()

    available: list[SearchProvider] = [
        OpenAlexProvider(context),
        CrossrefProvider(context),
        SemanticScholarProvider(context),
        ArxivProvider(),
    ]
    requested = set(providers) if providers else {provider.name for provider in available}
    selected = [provider for provider in available if provider.name in requested]

    outcomes = await asyncio.gather(
        *(provider.search(query, per_provider) for provider in selected),
        return_exceptions=True,
    )

    warnings: list[SearchWarning] = []
    candidates: dict[str, dict] = {}

    for provider, outcome in zip(selected, outcomes):
        if isinstance(outcome, Exception):
            warnings.append(
                SearchWarning(
                    provider=provider.name,
                    message=str(outcome) or "Search failed",
                )
            )
            continue
        for rank, result in enumerate(outcome):
            key = (
                f"doi:{result.doi.lower()}"
                if result.doi
                else f"title:{_title_key(result.title)}|{result.year or ''}"
            )
            score = 1 / (rank + 1)
            existing = candidates.get(key)
            if existing:
                existing["result"] = _merge(existing["result"], result)
                existing["score"] += score
                existing["hits"] += 1
                existing["providers"].add(provider.name)
            else:
                candidates[key] = {
                    "result": result,
                    "score": score,
                    "hits": 1,
                    "providers": {provider.name},
                }

    ordered = sorted(
        candidates.values(),
        key=lambda item: (item["score"], item["result"].cited_by_count or 0),
        reverse=True,
    )[:limit]

    results: list[SearchResultResponse] = []
    for item in ordered:
        result: SearchResultResponse = item["result"]
        results.append(
            result.model_copy(
                update={
                    "extra": {
                        **result.extra,
                        "dedupeHits": item["hits"],
                        "foundIn": sorted(item["providers"]),
                    }
                }
            )
        )

    if len(results) < min(limit, 5):
        warnings.append(
            SearchWarning(
                provider="aggregate",
                message=(
                    f"Only {len(results)} unique sources were found. "
                    "Try a broader query or add another provider."
                ),
            )
        )

    return AggregateResult(query=query, results=results, warnings=warnings)
