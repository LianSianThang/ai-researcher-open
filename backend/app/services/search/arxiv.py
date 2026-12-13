from __future__ import annotations

import re
from typing import Any

import feedparser
import httpx

from app.schemas.sources import SearchResultResponse
from app.services.search.base import build_result, normalize_doi, parse_year, split_display_name, strip_tags


class ArxivProvider:
    name = "arxiv"

    async def search(self, query: str, limit: int) -> list[SearchResultResponse]:
        params = {
            "search_query": f"all:{query}",
            "start": 0,
            "max_results": min(50, max(limit, 10)),
            "sortBy": "relevance",
            "sortOrder": "descending",
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get("https://export.arxiv.org/api/query", params=params)
            response.raise_for_status()
            xml = response.text

        feed = feedparser.parse(xml)
        results: list[SearchResultResponse] = []
        for entry in feed.entries:
            title = entry.get("title")
            if not title:
                continue
            authors = [
                author
                for item in entry.get("authors", [])
                if (author := split_display_name(item.get("name", "")))
            ]
            links = entry.get("links", [])
            abstract_url = next(
                (link.get("href") for link in links if link.get("rel") == "alternate"),
                entry.get("id"),
            )
            arxiv_doi = entry.get("arxiv_doi")
            journal_ref = entry.get("arxiv_journal_ref")
            results.append(
                build_result(
                    title=strip_tags(title) or "Untitled",
                    authors=authors,
                    year=parse_year(entry.get("published")),
                    doi=normalize_doi(arxiv_doi),
                    url=abstract_url,
                    venue=journal_ref or "arXiv",
                    abstract=strip_tags(entry.get("summary")),
                    source_type="preprint",
                    provider=self.name,
                    cited_by_count=None,
                    extra={
                        "arxivId": entry.get("id"),
                        "journalRef": journal_ref,
                    },
                )
            )
        return results
