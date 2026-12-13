from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

import fitz
import trafilatura
from bs4 import BeautifulSoup

from app.core.errors import unprocessable


@dataclass
class PdfContent:
    page_count: int
    pages: list[tuple[int, str]]


@dataclass
class WebContent:
    title: str
    text: str
    author: str | None = None
    published_at: str | None = None


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_pdf(data: bytes) -> PdfContent:
    try:
        document = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise unprocessable("Could not open the PDF") from exc

    pages: list[tuple[int, str]] = []
    try:
        for index, page in enumerate(document):
            text = page.get_text("text") or ""
            text = re.sub(r"[ \t]+", " ", text)
            text = re.sub(r"\n{3,}", "\n\n", text).strip()
            if text:
                pages.append((index + 1, text))
        page_count = document.page_count
    finally:
        document.close()

    if not pages:
        raise unprocessable(
            "The PDF has no extractable text. It may be a scan; OCR support is a later phase."
        )
    return PdfContent(page_count=page_count, pages=pages)


def extract_web(html: str, url: str) -> WebContent:
    soup = BeautifulSoup(html, "lxml")
    title = (
        (soup.find("meta", property="og:title") or {}).get("content")
        or (soup.find("meta", attrs={"name": "citation_title"}) or {}).get("content")
        or (soup.title.string if soup.title and soup.title.string else None)
        or (soup.find("h1").get_text(" ", strip=True) if soup.find("h1") else None)
        or url
    )

    author = None
    for selector in [
        {"name": "author"},
        {"name": "citation_author"},
        {"property": "article:author"},
    ]:
        tag = soup.find("meta", attrs=selector)
        if tag and tag.get("content"):
            author = tag["content"].strip()
            break

    published_at = None
    for selector in [
        {"property": "article:published_time"},
        {"name": "citation_publication_date"},
        {"name": "date"},
    ]:
        tag = soup.find("meta", attrs=selector)
        if tag and tag.get("content"):
            published_at = tag["content"].strip()
            break

    text = trafilatura.extract(
        html,
        url=url,
        include_comments=False,
        include_tables=True,
        favor_recall=True,
    )
    if not text:
        for tag in soup(["script", "style", "noscript", "svg", "nav", "footer", "header", "aside"]):
            tag.decompose()
        text = soup.get_text("\n", strip=True)

    text = re.sub(r"[ \t]+", " ", text or "")
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if not text:
        raise unprocessable("No readable text was found at this URL")

    return WebContent(
        title=re.sub(r"\s+", " ", str(title)).strip(),
        text=text,
        author=author,
        published_at=published_at,
    )
