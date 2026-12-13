from __future__ import annotations

from typing import Any

import httpx

from app.schemas.common import Author
from app.schemas.sources import SearchResultResponse
from app.services.search.base import (
    ProviderContext,
    build_result,
    get_json,
    map_source_type,
    normalize_doi,
    parse_year,
    strip_tags,
)


class CrossrefProvider:
    name = "crossref"

    def __init__(self, context: ProviderContext) -> None:
        self.context = context

    async def search(self, query: str, limit: int) -> list[SearchResultResponse]:
        params: dict[str, Any] = {
            "query.bibliographic": query,
            "rows": min(50, max(limit, 10)),
            "select": (
                "DOI,title,author,issued,published-print,published-online,"
                "container-title,publisher,abstract,type,is-referenced-by-count,"
                "volume,issue,page,URL"
            ),
        }
        if self.context.contact_email:
            params["mailto"] = self.context.contact_email

        async with httpx.AsyncClient(timeout=25.0) as client:
            data = await get_json(client, "https://api.crossref.org/works", params=params)

        results: list[SearchResultResponse] = []
        for item in (data.get("message") or {}).get("items", []):
            titles = item.get("title") or []
            if not titles:
                continue
            date_parts = (
                (item.get("issued") or {}).get("date-parts")
                or (item.get("published-print") or {}).get("date-parts")
                or (item.get("published-online") or {}).get("date-parts")
                or [[]]
            )
            year = parse_year(date_parts[0][0]) if date_parts[0] else None

            authors: list[Author] = []
            for author in item.get("author", []):
                family = author.get("family") or author.get("name")
                if family:
                    authors.append(Author(family=family, given=author.get("given")))

            results.append(
                build_result(
                    title=strip_tags(titles[0]) or "Untitled",
                    authors=authors,
                    year=year,
                    doi=normalize_doi(item.get("DOI")),
                    url=item.get("URL"),
                    venue=(item.get("container-title") or [None])[0],
                    abstract=strip_tags(item.get("abstract")),
                    source_type=map_source_type(item.get("type")),
                    provider=self.name,
                    cited_by_count=item.get("is-referenced-by-count"),
                    extra={
                        "volume": item.get("volume"),
                        "issue": item.get("issue"),
                        "pages": item.get("page"),
                        "publisher": item.get("publisher"),
                    },
                )
            )
        return results
