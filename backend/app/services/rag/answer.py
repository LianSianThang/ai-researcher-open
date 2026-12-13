from __future__ import annotations

import re
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.db.models import Source
from app.schemas.sources import AskResponse, CitationRef, Passage
from app.services.citation.harvard import (
    CitationSource,
    build_reference_list,
    format_in_text,
)
from app.services.llm.types import ChatMessage, LLMProvider
from app.services.rag.retrieval import RetrievedPassage

MARKER = re.compile(r"\[S(\d+)\]")
PAREN_CITATION = re.compile(r"\(([^()]{2,240}?(?:\b(?:1[89]\d{2}|20\d{2})\b|n\.d\.)[^()]{0,80})\)")
YEAR = re.compile(r"\b(1[89]\d{2}|20\d{2}|n\.d\.)\b")
PAGE = re.compile(r"\bp{1,2}\.\s*(\d+(?:\s*[-–]\s*\d+)?)", re.IGNORECASE)


@dataclass
class AnswerResult:
    response: AskResponse
    passages: list[RetrievedPassage] = field(default_factory=list)


def _source_label(source: Source) -> str:
    families = [author.get("family", "") for author in (source.authors or []) if author.get("family")]
    if not families:
        return "Untitled source"
    if len(families) == 1:
        return families[0]
    if len(families) <= 3:
        return ", ".join(families[:-1]) + f" and {families[-1]}"
    return f"{families[0]} et al."


def _build_context(passages: list[RetrievedPassage]) -> tuple[str, dict[str, tuple[Source, int | None, str]]]:
    blocks: list[str] = []
    markers: dict[str, tuple[Source, int | None, str]] = {}
    seen_sources: dict[str, str] = {}

    for index, passage in enumerate(passages, start=1):
        source = passage.source
        marker = seen_sources.get(source.id)
        if marker is None:
            marker = f"S{len(seen_sources) + 1}"
            seen_sources[source.id] = marker
        markers[marker] = (source, passage.chunk.page, passage.chunk.text)
        page_note = f", p. {passage.chunk.page}" if passage.chunk.page else ""
        blocks.append(
            f"[{marker}] {source.title} — {_source_label(source)}"
            f" ({source.year or 'no date'}){page_note}\n{passage.chunk.text}"
        )
    return "\n\n".join(blocks), markers


def _reference_map(sources: list[Source]) -> dict[str, str]:
    citations = [CitationSource.from_model(source) for source in sources]
    return {entry.id: entry.reference for entry in build_reference_list(citations)}


def _citation_ref(
    source: Source,
    *,
    page: int | None,
    reference_map: dict[str, str],
    marker: str,
    year_suffix: str = "",
) -> CitationRef:
    return CitationRef(
        marker=marker,
        source_id=source.id,
        title=source.title,
        reference=reference_map.get(source.id) or format_in_text(CitationSource.from_model(source)),
        page=page,
    )


def _markers_to_harvard(answer: str, markers: dict[str, tuple[Source, int | None, str]]) -> str:
    def replace(match: re.Match[str]) -> str:
        entry = markers.get(f"S{match.group(1)}")
        if not entry:
            return match.group(0)
        source, page, _ = entry
        return format_in_text(CitationSource.from_model(source), page=page)

    return MARKER.sub(replace, answer)


def _mentions_to_citations(
    answer: str,
    sources: list[Source],
    reference_map: dict[str, str],
) -> list[CitationRef]:
    found: list[CitationRef] = []
    seen: set[tuple[str, int | None]] = set()

    by_family: dict[str, list[Source]] = {}
    for source in sources:
        for author in source.authors or []:
            family = str(author.get("family") or "").strip().lower()
            if family:
                by_family.setdefault(family, []).append(source)

    for match in PAREN_CITATION.finditer(answer):
        inner = match.group(1)
        year_match = YEAR.search(inner)
        if not year_match:
            continue
        year_text = year_match.group(1)
        page_match = PAGE.search(inner)
        page = int(page_match.group(1).split("-")[0]) if page_match else None
        for part in inner.split(";"):
            lowered = part.lower()
            for family, candidates in by_family.items():
                if family not in lowered:
                    continue
                for source in candidates:
                    expected = str(source.year) if source.year else "n.d."
                    if year_text != expected:
                        continue
                    key = (source.id, page)
                    if key in seen:
                        continue
                    seen.add(key)
                    found.append(
                        _citation_ref(
                            source,
                            page=page,
                            reference_map=reference_map,
                            marker=inner.strip(),
                        )
                    )
    return found


def _extractive_answer(
    passages: list[RetrievedPassage],
    reference_map: dict[str, str],
) -> AnswerResult:
    if not passages:
        return AnswerResult(
            response=AskResponse(
                answer=(
                    "I could not find relevant passages in this project's sources. "
                    "Add full text or PDFs, then try again."
                ),
                mode="extractive",
                citations=[],
                passages=[],
                warnings=["No matching passages were retrieved."],
                grounded=False,
            )
        )

    citations: list[CitationRef] = []
    lines: list[str] = []
    for passage in passages[:3]:
        source = passage.source
        citation = format_in_text(
            CitationSource.from_model(source), page=passage.chunk.page
        )
        snippet = re.sub(r"\s+", " ", passage.chunk.text).strip()
        if len(snippet) > 420:
            snippet = snippet[:420].rsplit(" ", 1)[0] + "…"
        lines.append(f"- “{snippet}” {citation}")
        citations.append(
            _citation_ref(
                source,
                page=passage.chunk.page,
                reference_map=reference_map,
                marker=citation,
            )
        )

    return AnswerResult(
        response=AskResponse(
            answer=(
                "No language model is configured, so this is an extractive answer built "
                "from the most relevant passages:\n\n" + "\n".join(lines)
            ),
            mode="extractive",
            citations=citations,
            passages=[
                Passage(
                    source_id=passage.source.id,
                    source_title=passage.source.title,
                    page=passage.chunk.page,
                    text=passage.chunk.text[:1200],
                    score=round(passage.score, 4),
                )
                for passage in passages
            ],
            warnings=[],
            grounded=True,
        )
    )


async def answer_question(
    session: Session,
    *,
    project_id: str,
    question: str,
    passages: list[RetrievedPassage],
    llm: LLMProvider | None,
    output_genre: str = "literature_review",
) -> AnswerResult:
    sources: list[Source] = []
    seen: set[str] = set()
    for passage in passages:
        if passage.source.id not in seen:
            sources.append(passage.source)
            seen.add(passage.source.id)

    reference_map = _reference_map(sources)
    if llm is None:
        return _extractive_answer(passages, reference_map)

    context, markers = _build_context(passages)
    if not context:
        return _extractive_answer(passages, reference_map)

    genre_hint = {
        "essay": "an academic essay",
        "literature_review": "a literature review",
        "research_report": "a research report",
        "debate_brief": "a balanced debate brief",
        "annotated_bibliography": "an annotated bibliography",
    }.get(output_genre, "a literature review")

    messages = [
        ChatMessage(
            role="system",
            content=(
                "You are a meticulous research assistant writing in English. "
                f"Produce {genre_hint} prose grounded ONLY in the supplied CONTEXT. "
                "Use Harvard in-text citations in the form (Family, Year, p. X) or "
                "(Family, Year) when no page is available. Never invent sources, "
                "authors, years, quotations, or page numbers. If the context is "
                "insufficient, say so explicitly. Keep the answer focused and "
                "synthesise across sources rather than listing them one by one."
            ),
        ),
        ChatMessage(
            role="user",
            content=(
                f"RESEARCH QUESTION:\n{question}\n\n"
                f"CONTEXT:\n{context}\n\n"
                "Write the answer now. Cite every factual claim."
            ),
        ),
    ]

    try:
        result = await llm.chat(messages, temperature=0.2, max_tokens=1600)
    except Exception:  # noqa: BLE001 - fall back rather than lose the request
        fallback = _extractive_answer(passages, reference_map)
        fallback.response.warnings.append(
            "The language model request failed, so an extractive answer was returned."
        )
        return fallback

    text = _markers_to_harvard(result.text.strip(), markers)
    citations = _mentions_to_citations(text, sources, reference_map)

    warnings: list[str] = []
    if not citations:
        warnings.append(
            "The model did not produce verifiable Harvard citations. Check the passages below."
        )
    if not text:
        return _extractive_answer(passages, reference_map)

    return AnswerResult(
        response=AskResponse(
            answer=text,
            mode="llm",
            citations=citations,
            passages=[
                Passage(
                    source_id=passage.source.id,
                    source_title=passage.source.title,
                    page=passage.chunk.page,
                    text=passage.chunk.text[:1200],
                    score=round(passage.score, 4),
                )
                for passage in passages
            ],
            warnings=warnings,
            grounded=bool(citations),
        )
    )
