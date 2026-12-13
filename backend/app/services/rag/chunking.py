from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class TextChunk:
    text: str
    page: int | None = None
    index: int = 0


def estimate_tokens(text: str) -> int:
    return max(1, (len(text) + 3) // 4)


def _split_long_block(block: str, max_chars: int) -> list[str]:
    if len(block) <= max_chars:
        return [block]
    sentences = re.split(r"(?<=[.!?])\s+", block)
    pieces: list[str] = []
    current = ""
    for sentence in sentences:
        if len(sentence) > max_chars:
            if current:
                pieces.append(current)
                current = ""
            for offset in range(0, len(sentence), max_chars):
                pieces.append(sentence[offset : offset + max_chars])
            continue
        if current and len(current) + len(sentence) + 1 > max_chars:
            pieces.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        pieces.append(current)
    return pieces


def chunk_text(
    text: str,
    max_chars: int = 1200,
    overlap_chars: int = 180,
) -> list[str]:
    normalized = re.sub(r"\r\n", "\n", text)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized).strip()
    if not normalized:
        return []

    blocks: list[str] = []
    for block in re.split(r"\n{2,}", normalized):
        blocks.extend(_split_long_block(block.strip(), max_chars))

    chunks: list[str] = []
    current = ""
    for block in blocks:
        if not block:
            continue
        if not current:
            current = block
            continue
        if len(current) + len(block) + 2 <= max_chars:
            current += f"\n\n{block}"
            continue

        value = re.sub(r"\s+", " ", current).strip()
        if value:
            chunks.append(value)
        overlap = value[-overlap_chars:] if overlap_chars > 0 else ""
        if overlap:
            overlap = overlap[overlap.find(" ") + 1 :] if " " in overlap else overlap
        current = f"{overlap}\n\n{block}".strip() if overlap else block

        while len(current) > max_chars:
            pieces = _split_long_block(current, max_chars)
            if len(pieces) <= 1:
                break
            value = re.sub(r"\s+", " ", pieces[0]).strip()
            if value:
                chunks.append(value)
            current = "\n\n".join(pieces[1:])

    value = re.sub(r"\s+", " ", current).strip()
    if value:
        chunks.append(value)

    # Remove accidental duplicates and tiny overlap-only fragments.
    result: list[str] = []
    for chunk in chunks:
        if len(chunk) <= 20:
            continue
        if result and chunk == result[-1]:
            continue
        result.append(chunk)
    return result


def chunk_pages(
    pages: list[tuple[int, str]],
    max_chars: int = 1200,
    overlap_chars: int = 180,
) -> list[TextChunk]:
    result: list[TextChunk] = []
    for page_number, page_text in pages:
        for chunk in chunk_text(page_text, max_chars=max_chars, overlap_chars=overlap_chars):
            result.append(TextChunk(text=chunk, page=page_number, index=len(result)))
    return result
