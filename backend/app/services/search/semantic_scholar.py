from __future__ import annotations

import httpx

from app.schemas.sources import SearchResultResponse
from app.services.search.base import (
    ProviderContext,
    build_result,
    map_source_type,
    normalize_doi,
    parse_year,
    split_display_name,
    strip_tags,
)


class SemanticScholarProvider:
    name = "semantic_scholar"

    def __init__(self, context: ProviderContext) -> None:
        self.context = context

    async def search(self, query: str, limit: int) -> list[SearchResultResponse]:
        params = {
            "query": query,
            "limit": min(100, max(limit, 10)),
            "fields": (
                "title,authors,year,venue,abstract,externalIds,url,"
                "citationCount,publicationTypes,journal"
            ),
        }
        headers = {"accept": "application/json"}
        if self.context.semantic_scholar_api_key:
            headers["x-api-key"] = self.context.semantic_scholar_api_key

        async with httpx.AsyncClient(timeout=25.0) as client:
            response = await client.get(
                "https://api.semanticscholar.org/graph/v1/paper/search",
                params=params,
                headers=headers,
            )
            response.raise_for_status()
            data = response.json()

        results: list[SearchResultResponse] = []
        for paper in data.get("data", []):
            title = paper.get("title")
            if not title:
                continue
            external = paper.get("externalIds") or {}
            authors = [
                author
                for entry in paper.get("authors", [])
                if (author := split_display_name(entry.get("name", "")))
            ]
            arxiv_id = external.get("ArXiv")
            url = paper.get("url") or (f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else None)
            journal = paper.get("journal") or {}
            publication_types = paper.get("publicationTypes") or []
            results.append(
                build_result(
                    title=strip_tags(title) or "Untitled",
                    authors=authors,
                    year=parse_year(paper.get("year")),
                    doi=normalize_doi(external.get("DOI")),
                    url=url,
                    venue=paper.get("venue") or journal.get("name"),
                    abstract=strip_tags(paper.get("abstract")),
                    source_type=map_source_type(publication_types[0] if publication_types else "journal"),
                    provider=self.name,
                    cited_by_count=paper.get("citationCount"),
                    extra={
                        "volume": journal.get("volume"),
                        "pages": journal.get("pages"),
                        "semanticScholarId": paper.get("paperId"),
                        "arxivId": arxiv_id,
                    },
                )
            )
        return results
