from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal

SourceType = Literal[
    "journal_article",
    "book",
    "book_chapter",
    "conference_paper",
    "preprint",
    "report",
    "webpage",
    "thesis",
    "dataset",
    "other",
]

MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]


@dataclass
class Author:
    family: str
    given: str | None = None


@dataclass
class CitationSource:
    id: str
    title: str
    authors: list[Author] = field(default_factory=list)
    year: int | None = None
    doi: str | None = None
    url: str | None = None
    venue: str | None = None
    container_title: str | None = None
    publisher: str | None = None
    place: str | None = None
    volume: str | None = None
    issue: str | None = None
    pages: str | None = None
    edition: str | None = None
    editors: list[Author] = field(default_factory=list)
    source_type: SourceType | None = None
    accessed_at: date | None = None

    @classmethod
    def from_model(cls, source: Any) -> "CitationSource":
        extra = getattr(source, "extra", None) or {}
        authors = [
            Author(family=str(item.get("family", "")), given=item.get("given"))
            for item in (getattr(source, "authors", None) or [])
            if item.get("family")
        ]
        editors = [
            Author(family=str(item.get("family", "")), given=item.get("given"))
            for item in (extra.get("editors") or [])
            if item.get("family")
        ]
        accessed = extra.get("accessedAt") or extra.get("accessed_at")
        accessed_date: date | None = None
        if isinstance(accessed, date):
            accessed_date = accessed
        elif isinstance(accessed, str):
            try:
                accessed_date = date.fromisoformat(accessed[:10])
            except ValueError:
                accessed_date = None
        return cls(
            id=str(getattr(source, "id", "")),
            title=str(getattr(source, "title", "")),
            authors=authors,
            year=getattr(source, "year", None),
            doi=getattr(source, "doi", None),
            url=getattr(source, "url", None),
            venue=getattr(source, "venue", None),
            container_title=extra.get("containerTitle") or extra.get("container_title"),
            publisher=extra.get("publisher"),
            place=extra.get("place"),
            volume=extra.get("volume"),
            issue=extra.get("issue"),
            pages=extra.get("pages"),
            edition=extra.get("edition"),
            editors=editors,
            source_type=getattr(source, "source_type", None) or "other",
            accessed_at=accessed_date,
        )


@dataclass
class ReferenceEntry:
    id: str
    reference: str
    in_text: str
    source: CitationSource


def _clean(value: str | None) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def _clean_title(value: str) -> str:
    return re.sub(r"\.$", "", _clean(value))


def _initials(given: str | None) -> str:
    if not given:
        return ""
    parts = [part for part in re.split(r"[\s.]+", given) if part]
    return " ".join(f"{part[0].upper()}." for part in parts)


def _reference_author(author: Author) -> str:
    family = _clean(author.family)
    given = _initials(author.given)
    return f"{family}, {given}" if given else family


def _format_authors_reference(authors: list[Author]) -> str:
    names = [_reference_author(author) for author in authors if _clean(author.family)]
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    if len(names) == 3:
        return f"{names[0]}, {names[1]} and {names[2]}"
    return f"{names[0]} et al."


def _format_authors_in_text(authors: list[Author]) -> str:
    names = [_clean(author.family) for author in authors if _clean(author.family)]
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    if len(names) == 3:
        return f"{names[0]}, {names[1]} and {names[2]}"
    return f"{names[0]} et al."


def _short_title(title: str) -> str:
    words = _clean_title(title).split()
    return " ".join(words[:6]) or "Untitled"


def _normalize_doi(doi: str | None) -> str | None:
    value = _clean(doi)
    value = re.sub(r"^https?://doi\.org/", "", value, flags=re.IGNORECASE)
    value = re.sub(r"^doi:\s*", "", value, flags=re.IGNORECASE)
    return value or None


def _format_access_date(value: date | None) -> str:
    value = value or date.today()
    return f"{value.day} {MONTHS[value.month - 1]} {value.year}"


def _infer_type(source: CitationSource) -> SourceType:
    if source.source_type:
        return source.source_type
    if source.doi and source.venue:
        return "journal_article"
    if source.container_title:
        return "book_chapter"
    if source.url and not source.venue:
        return "webpage"
    if source.publisher:
        return "book"
    return "other"


def _with_full_stop(value: str) -> str:
    trimmed = value.strip()
    if not trimmed:
        return ""
    return trimmed if re.search(r"[.!?]$", trimmed) else f"{trimmed}."


def _web_tail(source: CitationSource, access_date: date | None) -> str:
    parts: list[str] = []
    doi = _normalize_doi(source.doi)
    if doi:
        parts.append(f"doi: {doi}.")
    if source.url:
        parts.append(f"Available at: {source.url} (Accessed: {_format_access_date(source.accessed_at or access_date)}).")
    return " ".join(parts)


def format_in_text(
    source: CitationSource,
    page: int | str | None = None,
    year_suffix: str = "",
) -> str:
    authors = _format_authors_in_text(source.authors)
    year = f"{source.year or 'no date'}{year_suffix}"
    label = authors or f"‘{_short_title(source.title)}’"
    if page is not None and str(page).strip():
        return f"({label}, {year}, p. {page})"
    return f"({label}, {year})"


def format_reference(
    source: CitationSource,
    year_suffix: str = "",
    access_date: date | None = None,
) -> str:
    source_type = _infer_type(source)
    authors = _format_authors_reference(source.authors)
    year = f"({source.year or 'no date'}{year_suffix})"
    title = _clean_title(source.title)
    italic = f"*{title}*"
    quoted = f"‘{title}’"
    venue = _clean(source.venue)
    container = _clean(source.container_title)
    publisher = _clean(source.publisher)
    place = _clean(source.place)
    edition = _clean(source.edition)
    volume = _clean(source.volume)
    issue = _clean(source.issue)
    pages = _clean(source.pages)
    doi = _normalize_doi(source.doi)

    head = f"{authors} {year}" if authors else f"{quoted} {year}"
    head_italic = f"{authors} {year} {italic}" if authors else f"{italic} {year}"

    if source_type == "journal_article":
        text = f"{authors} {year} {quoted}" if authors else f"{quoted} {year}"
        if venue:
            text += f", *{venue}*"
        if volume:
            text += f", {volume}{f'({issue})' if issue else ''}"
        if pages:
            text += f", pp. {pages}"
        text = _with_full_stop(text)
        if doi:
            text += f" doi: {doi}."
        elif source.url:
            text += f" {_web_tail(source, access_date)}"
        return text

    if source_type == "book":
        text = head_italic
        if edition:
            edition_label = edition if re.search(r"edn", edition, re.IGNORECASE) else f"{edition} edn"
            text += f". {edition_label}"
        publication = ": ".join(part for part in [place, publisher] if part)
        if publication:
            text += f". {publication}"
        text = _with_full_stop(text)
        if doi:
            text += f" doi: {doi}."
        elif source.url:
            text += f" {_web_tail(source, access_date)}"
        return text

    if source_type == "book_chapter":
        editors = ""
        if source.editors:
            editor_names = _format_authors_reference(source.editors)
            label = "ed." if len(source.editors) == 1 else "eds"
            editors = f"{editor_names} ({label}) "
        book_title = container or venue or "Edited volume"
        text = f"{head} {quoted}, in {editors}*{book_title}*"
        publication = ": ".join(part for part in [place, publisher] if part)
        if publication:
            text += f". {publication}"
        if pages:
            text += f", pp. {pages}"
        text = _with_full_stop(text)
        if doi:
            text += f" doi: {doi}."
        elif source.url:
            text += f" {_web_tail(source, access_date)}"
        return text

    if source_type == "conference_paper":
        text = f"{head} {quoted}"
        if venue:
            text += f", *{venue}*"
        if pages:
            text += f", pp. {pages}"
        text = _with_full_stop(text)
        if doi:
            text += f" doi: {doi}."
        elif source.url:
            text += f" {_web_tail(source, access_date)}"
        return text

    if source_type == "preprint":
        text = f"{head} {quoted}. Preprint"
        if venue:
            text += f", *{venue}*"
        text = _with_full_stop(text)
        if doi:
            text += f" doi: {doi}."
        elif source.url:
            text += f" {_web_tail(source, access_date)}"
        return text

    if source_type == "webpage":
        text = _with_full_stop(head_italic)
        if source.url:
            text += f" {_web_tail(source, access_date)}"
        elif doi:
            text += f" doi: {doi}."
        return text

    if source_type == "report":
        text = head_italic
        publication = ": ".join(part for part in [place, publisher] if part)
        if publication:
            text += f". {publication}"
        text = _with_full_stop(text)
        if doi:
            text += f" doi: {doi}."
        elif source.url:
            text += f" {_web_tail(source, access_date)}"
        return text

    if source_type == "thesis":
        text = f"{head_italic}. Thesis"
        if publisher:
            text += f". {publisher}"
        text = _with_full_stop(text)
        if doi:
            text += f" doi: {doi}."
        elif source.url:
            text += f" {_web_tail(source, access_date)}"
        return text

    if source_type == "dataset":
        text = _with_full_stop(f"{head_italic}. Dataset")
        if doi:
            text += f" doi: {doi}."
        elif source.url:
            text += f" {_web_tail(source, access_date)}"
        return text

    text = head_italic
    publication = ": ".join(part for part in [place, publisher] if part)
    if publication:
        text += f". {publication}"
    text = _with_full_stop(text)
    if doi:
        text += f" doi: {doi}."
    elif source.url:
        text += f" {_web_tail(source, access_date)}"
    return text


def _first_family(source: CitationSource) -> str:
    return _clean(source.authors[0].family).lower() if source.authors else ""


def _sort_key(source: CitationSource) -> tuple[str, int, str]:
    return (
        _first_family(source) or _clean_title(source.title).lower(),
        source.year or 0,
        source.title.lower(),
    )


def build_reference_list(
    sources: list[CitationSource],
    access_date: date | None = None,
) -> list[ReferenceEntry]:
    usable = [source for source in sources if _clean(source.title)]
    ordered = sorted(usable, key=_sort_key)

    groups: dict[str, list[CitationSource]] = {}
    for source in ordered:
        key = f"{_first_family(source) or _clean_title(source.title).lower()}|{source.year or 'nd'}"
        groups.setdefault(key, []).append(source)

    suffixes: dict[int, str] = {}
    for group in groups.values():
        if len(group) < 2:
            continue
        for index, source in enumerate(group):
            suffixes[id(source)] = chr(ord("a") + index)

    entries: list[ReferenceEntry] = []
    for source in ordered:
        suffix = suffixes.get(id(source), "")
        entries.append(
            ReferenceEntry(
                id=source.id,
                reference=format_reference(source, suffix, access_date),
                in_text=format_in_text(source, year_suffix=suffix),
                source=source,
            )
        )
    return entries


def format_reference_list(
    sources: list[CitationSource],
    access_date: date | None = None,
) -> str:
    return "\n\n".join(entry.reference for entry in build_reference_list(sources, access_date))
