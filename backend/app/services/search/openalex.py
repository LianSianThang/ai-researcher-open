from __future__ import annotations

from typing import Any

import httpx

from app.services.search.base import (
    ProviderContext,
    build_result,
    get_json,
    map_source_type,
    normalize_doi,
    split_display_name,
)
from app.schemas.sources import SearchResultResponse


def _reconstruct_abstract(index: dict[str, list[int]] | None) -> str | None:
    if not index:
        return None
    positions: list[str | None] = []
    for word, indexes in index.items():
        for position in indexes:
            if 0 <= position < 100_000:
                if len(positions) <= position:
                    positions.extend([None] * (position + 1 - len(positions)))
                positions[position] = word
    text = " ".join(word for word in positions if word)
    return text or None


class OpenAlexProvider:
    name = "openalex"

    def __init__(self, context: ProviderContext) -> None:
        self.context = context

    async def search(self, query: str, limit: int) -> list[SearchResultResponse]:
        params: dict[str, Any] = {
            "search": query,
            "per-page": min(50, max(limit, 10)),
            "sort": "relevance_score:desc",
        }
        if self.context.contact_email:
            params["mailto"] = self.context.contact_email

        async with httpx.AsyncClient(timeout=25.0) as client:
            data = await get_json(client, "https://api.openalex.org/works", params=params)

        results: list[SearchResultResponse] = []
        for work in data.get("results", []):
            title = work.get("display_name")
            if not title:
                continue
            authors = [
                author
                for authorship in work.get("authorships", [])
                if (author := split_display_name((authorship.get("author") or {}).get("display_name", "")))
            ]
            biblio = work.get("biblio") or {}
            first_page = biblio.get("first_page")
            last_page = biblio.get("last_page")
            pages = None
            if first_page:
                pages = f"{first_page}-{last_page}" if last_page and last_page != first_page else first_page
            location = work.get("primary_location") or {}
            source = location.get("source") or {}
            results.append(
                build_result(
                    title=title,
                    authors=authors,
                    year=work.get("publication_year"),
                    doi=normalize_doi(work.get("doi")),
                    url=location.get("landing_page_url") or work.get("doi"),
                    venue=source.get("display_name"),
                    abstract=_reconstruct_abstract(work.get("abstract_inverted_index")),
                    source_type=map_source_type(work.get("type")),
                    provider=self.name,
                    cited_by_count=work.get("cited_by_count"),
                    extra={
                        "volume": biblio.get("volume"),
                        "issue": biblio.get("issue"),
                        "pages": pages,
                        "publisher": source.get("host_organization_name"),
                        "openalexId": work.get("id"),
                    },
                )
            )
        return results
