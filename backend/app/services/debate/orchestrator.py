from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError, unprocessable
from app.db.models import DebateMessage, DebateRun, Project, Source, User
from app.services.citation.harvard import CitationSource, build_reference_list, format_in_text
from app.services.embeddings.types import EmbeddingProvider
from app.services.llm.types import ChatMessage, LLMProvider
from app.services.rag.retrieval import RetrievedPassage, retrieve_passages

logger = logging.getLogger(__name__)

MARKER = re.compile(r"\[S(\d+)\]")
CODE_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)

AGENT_ROLES = [
    ("Lead advocate", "Build the strongest evidence-based case for the most defensible answer."),
    ("Critical challenger", "Stress-test the emerging case, attack weak evidence and hidden assumptions."),
    ("Methodologist", "Appraise study designs, samples, measurement and validity of the evidence."),
    ("Synthesiser", "Integrate competing findings and identify where the evidence genuinely converges."),
    ("Contextualist", "Situate the evidence in its historical, social and disciplinary context."),
    ("Ethicist", "Examine ethical stakes, affected groups and normative assumptions."),
    ("Practitioner", "Translate the evidence into practical implications and implementation constraints."),
    ("Devil's advocate", "Defend the strongest opposing position and expose groupthink."),
]

VERDICT_LABELS = {
    "supported",
    "leaning_supported",
    "contested",
    "leaning_opposed",
    "opposed",
    "insufficient",
}


@dataclass
class Evidence:
    source: Source
    text: str
    page: int | None = None
    marker: str = ""


@dataclass
class DebateSettings:
    debater_count: int
    debate_rounds: int
    min_sources: int
    strict_source_minimum: bool
    output_genre: str


def _source_label(source: Source) -> str:
    families = [author.get("family", "") for author in (source.authors or []) if author.get("family")]
    if not families:
        return "Untitled source"
    if len(families) == 1:
        return families[0]
    if len(families) <= 3:
        return ", ".join(families[:-1]) + f" and {families[-1]}"
    return f"{families[0]} et al."


def _reference_map(sources: list[Source]) -> dict[str, str]:
    citations = [CitationSource.from_model(source) for source in sources]
    return {entry.id: entry.reference for entry in build_reference_list(citations)}


async def gather_evidence(
    session: Session,
    *,
    project_id: str,
    question: str,
    embedder: EmbeddingProvider | None,
    max_passages: int = 12,
) -> list[Evidence]:
    passages: list[RetrievedPassage] = await retrieve_passages(
        session,
        project_id=project_id,
        question=question,
        top_k=max_passages,
        embedder=embedder,
    )

    seen_pairs: set[tuple[str, str]] = set()
    evidence: list[Evidence] = []
    for passage in passages:
        seen_pairs.add((passage.source.id, passage.chunk.text[:120]))
        evidence.append(
            Evidence(
                source=passage.source,
                text=passage.chunk.text,
                page=passage.chunk.page,
            )
        )

    sources = session.scalars(
        select(Source).where(Source.project_id == project_id).order_by(Source.created_at.asc())
    ).all()
    for source in sources:
        if source.abstract:
            snippet = source.abstract[:1600]
            if (source.id, snippet[:120]) in seen_pairs:
                continue
            if any(item.source.id == source.id for item in evidence):
                continue
            evidence.append(Evidence(source=source, text=snippet, page=None))

    marker_by_source: dict[str, str] = {}
    for item in evidence:
        if item.source.id not in marker_by_source:
            marker_by_source[item.source.id] = f"S{len(marker_by_source) + 1}"
        item.marker = marker_by_source[item.source.id]
    return evidence


def _context(evidence: list[Evidence]) -> str:
    blocks: list[str] = []
    for item in evidence:
        label = _source_label(item.source)
        year = item.source.year or "no date"
        page = f", p. {item.page}" if item.page else ""
        blocks.append(
            f"[{item.marker}] {item.source.title} — {label} ({year}){page}\n{item.text}"
        )
    return "\n\n".join(blocks)


def _markers_to_harvard(text: str, evidence: list[Evidence]) -> str:
    lookup = {item.marker: item for item in evidence}

    def replace(match: re.Match[str]) -> str:
        item = lookup.get(f"S{match.group(1)}")
        if not item:
            return match.group(0)
        return format_in_text(CitationSource.from_model(item.source), page=item.page)

    return MARKER.sub(replace, text)


def _message_citations(
    text: str,
    evidence: list[Evidence],
    reference_map: dict[str, str],
) -> list[dict]:
    seen: set[tuple[str, int | None]] = set()
    citations: list[dict] = []
    for match in MARKER.finditer(text):
        marker = f"S{match.group(1)}"
        item = next((entry for entry in evidence if entry.marker == marker), None)
        if item is None:
            continue
        key = (item.source.id, item.page)
        if key in seen:
            continue
        seen.add(key)
        citations.append(
            {
                "marker": marker,
                "sourceId": item.source.id,
                "title": item.source.title,
                "reference": reference_map.get(item.source.id),
                "page": item.page,
            }
        )
    return citations


def _agent_role(index: int) -> tuple[str, str]:
    return AGENT_ROLES[index % len(AGENT_ROLES)]


def _transcript(messages: list[DebateMessage]) -> str:
    lines: list[str] = []
    for message in messages[-12:]:
        content = message.content.strip()
        if len(content) > 3500:
            content = content[:3500] + "…"
        lines.append(f"Agent {message.agent_index + 1} ({message.role}):\n{content}")
    return "\n\n".join(lines)


def _parse_verdict(raw: str) -> dict:
    cleaned = CODE_FENCE.sub("", raw.strip())
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start >= 0 and end > start:
        cleaned = cleaned[start : end + 1]
    try:
        data = json.loads(cleaned)
    except (ValueError, TypeError):
        return {
            "verdict": "contested",
            "confidence": 0.4,
            "summary": raw.strip()[:1200] or "The debate did not produce a parsable verdict.",
            "agreements": [],
            "disagreements": [],
            "evidence_gaps": [],
            "dissent": "",
            "what_would_change": [],
        }

    def as_list(value: object) -> list[str]:
        if isinstance(value, list):
            return [str(item)[:600] for item in value if str(item).strip()][:8]
        if isinstance(value, str) and value.strip():
            return [value.strip()[:600]]
        return []

    label = str(data.get("verdict") or "contested").strip().lower().replace(" ", "_")
    if label not in VERDICT_LABELS:
        label = "contested"

    confidence = data.get("confidence", 0.5)
    try:
        confidence = float(confidence)
    except (TypeError, ValueError):
        confidence = 0.5
    if confidence > 1:
        confidence = confidence / 100
    confidence = max(0.0, min(1.0, confidence))

    return {
        "verdict": label,
        "confidence": confidence,
        "summary": str(data.get("summary") or "").strip()[:2000],
        "agreements": as_list(data.get("agreements")),
        "disagreements": as_list(data.get("disagreements")),
        "evidence_gaps": as_list(data.get("evidence_gaps")),
        "dissent": str(data.get("dissent") or "").strip()[:2000],
        "what_would_change": as_list(data.get("what_would_change")),
    }


async def _run_agent(
    llm: LLMProvider,
    *,
    index: int,
    role: str,
    brief: str,
    question: str,
    context: str,
    transcript: str,
    round_number: int,
    total_rounds: int,
) -> str:
    system = (
        "You are a rigorous participant in a multi-agent research debate. "
        f"Your role: {role}. {brief} "
        "Ground every substantive claim in the supplied evidence using Harvard "
        "in-text citations such as (Family, Year, p. X) or (Family, Year). "
        "You may refer to evidence as [S1], [S2] etc. in your draft; the system "
        "will convert them to Harvard citations. Never invent sources, statistics "
        "or page numbers. Be direct, concise and willing to disagree."
    )
    user_parts = [
        f"RESEARCH QUESTION:\n{question}",
        f"EVIDENCE:\n{context}",
    ]
    if transcript:
        user_parts.append(
            f"DEBATE SO FAR:\n{transcript}\n\nRespond to the strongest points made "
            "against your position. Concede what the evidence requires."
        )
    user_parts.append(
        f"This is round {round_number} of {total_rounds}. Write at most 320 words. "
        "End with a one-sentence position statement."
    )
    messages = [
        ChatMessage(role="system", content=system),
        ChatMessage(role="user", content="\n\n".join(user_parts)),
    ]
    result = await llm.chat(messages, temperature=0.45, max_tokens=800)
    return result.text


async def _run_judge(
    llm: LLMProvider,
    *,
    question: str,
    transcript: str,
    evidence_gaps_hint: str,
) -> dict:
    system = (
        "You are the impartial judge of a multi-agent research debate. "
        "Return ONLY a JSON object with these keys: verdict, confidence, summary, "
        "agreements, disagreements, evidence_gaps, dissent, what_would_change. "
        "verdict must be one of: supported, leaning_supported, contested, "
        "leaning_opposed, opposed, insufficient. confidence is 0..1. "
        "summary is 2-4 sentences. agreements/disagreements/evidence_gaps/"
        "what_would_change are arrays of short strings. dissent is a short "
        "paragraph giving the strongest minority view. Do not invent evidence."
    )
    user = (
        f"RESEARCH QUESTION:\n{question}\n\n"
        f"DEBATE TRANSCRIPT:\n{transcript}\n\n"
        f"KNOWN EVIDENCE GAPS:\n{evidence_gaps_hint or 'None noted.'}\n\n"
        "Judge the debate now and return the JSON object only."
    )
    result = await llm.chat(
        [ChatMessage(role="system", content=system), ChatMessage(role="user", content=user)],
        temperature=0.15,
        max_tokens=1400,
        json_mode=True,
    )
    return _parse_verdict(result.text)


def _debate_settings(project: Project) -> DebateSettings:
    from app.schemas.common import ProjectSettings

    merged = ProjectSettings.model_validate({**(project.settings or {})})
    return DebateSettings(
        debater_count=merged.debater_count,
        debate_rounds=merged.debate_rounds,
        min_sources=merged.min_sources,
        strict_source_minimum=merged.strict_source_minimum,
        output_genre=merged.output_genre,
    )


async def run_debate(
    session: Session,
    *,
    run: DebateRun,
    project: Project,
    user: User,
    llm: LLMProvider,
    embedder: EmbeddingProvider | None = None,
) -> DebateRun:
    settings = _debate_settings(project)
    question = run.question or project.research_question or project.title
    run.status = "running"
    run.started_at = datetime.now(timezone.utc)
    session.commit()

    try:
        sources = session.scalars(
            select(Source)
            .where(Source.project_id == project.id)
            .order_by(Source.created_at.asc())
        ).all()
        if len(sources) < settings.min_sources:
            message = (
                f"This debate needs at least {settings.min_sources} sources "
                f"but the project has {len(sources)}."
            )
            if settings.strict_source_minimum:
                raise unprocessable(message)
            logger.warning(message)

        evidence = await gather_evidence(
            session,
            project_id=project.id,
            question=question,
            embedder=embedder,
        )
        if not evidence:
            raise unprocessable(
                "No usable evidence was found. Add sources or full-text documents first."
            )

        reference_map = _reference_map([item.source for item in evidence])
        context = _context(evidence)
        messages: list[DebateMessage] = []

        for round_number in range(1, settings.debate_rounds + 1):
            transcript = _transcript(messages)
            for agent_index in range(settings.debater_count):
                role, brief = _agent_role(agent_index)
                try:
                    raw = await _run_agent(
                        llm,
                        index=agent_index,
                        role=role,
                        brief=brief,
                        question=question,
                        context=context,
                        transcript=transcript,
                        round_number=round_number,
                        total_rounds=settings.debate_rounds,
                    )
                except Exception as exc:  # noqa: BLE001 - one agent should not kill the run
                    logger.warning("Debate agent %s failed: %s", role, exc)
                    continue

                citations = _message_citations(raw, evidence, reference_map)
                content = _markers_to_harvard(raw.strip(), evidence)
                message = DebateMessage(
                    run_id=run.id,
                    round=round_number,
                    agent_index=agent_index,
                    role=role,
                    content=content,
                    citations=citations,
                )
                session.add(message)
                messages.append(message)
                session.commit()

        if not messages:
            raise AppError(
                502,
                "DEBATE_FAILED",
                "Every debate agent failed. Check your LLM provider and try again.",
            )

        transcript = _transcript(messages)
        gaps_hint = "; ".join(
            source.title
            for source in sources
            if not source.abstract
            and not any(item.source.id == source.id for item in evidence)
        )
        verdict = await _run_judge(
            llm,
            question=question,
            transcript=transcript,
            evidence_gaps_hint=gaps_hint,
        )
        run.verdict = verdict
        run.status = "completed"
        run.completed_at = datetime.now(timezone.utc)
        session.commit()
        return run
    except Exception as exc:
        run.status = "failed"
        run.error = str(exc)[:2000]
        run.completed_at = datetime.now(timezone.utc)
        session.commit()
        raise
