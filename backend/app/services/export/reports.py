from __future__ import annotations

import io
import re
from dataclasses import dataclass
from datetime import date
from html import escape

from docx import Document as DocxDocument
from docx.shared import Pt

from app.db.models import DebateMessage, DebateRun, Project, Source
from app.services.citation.harvard import CitationSource, build_reference_list


@dataclass
class ExportResult:
    content: bytes
    media_type: str
    filename: str


def _safe_filename(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._ -]+", "", value).strip()
    return cleaned.replace(" ", "-")[:80] or "ai-researcher-export"


def _references(sources: list[Source]) -> list[str]:
    entries = build_reference_list([CitationSource.from_model(source) for source in sources])
    return [entry.reference for entry in entries]


def _verdict_lines(run: DebateRun | None) -> list[str]:
    if run is None or not run.verdict:
        return []
    verdict = run.verdict
    lines = [
        f"**Verdict:** {str(verdict.get('verdict', '')).replace('_', ' ').title()}",
        f"**Confidence:** {round(float(verdict.get('confidence') or 0) * 100)}%",
        "",
        str(verdict.get("summary") or ""),
        "",
    ]
    for key, label in [
        ("agreements", "Agreements"),
        ("disagreements", "Disagreements"),
        ("evidence_gaps", "Evidence gaps"),
        ("what_would_change", "What would change the verdict"),
    ]:
        items = verdict.get(key) or []
        if items:
            lines.append(f"**{label}:**")
            lines.extend(f"- {item}" for item in items)
            lines.append("")
    dissent = verdict.get("dissent")
    if dissent:
        lines.extend([f"**Dissent:** {dissent}", ""])
    return lines


def _header_lines(project: Project, run: DebateRun | None) -> list[str]:
    lines = [
        f"# {project.title}",
        "",
    ]
    if project.research_question:
        lines.extend([f"**Research question:** {project.research_question}", ""])
    if project.subject:
        lines.extend([f"**Subject:** {project.subject}", ""])
    lines.append(f"**Generated:** {date.today().isoformat()}")
    lines.append("")
    if run:
        lines.extend([f"**Debate question:** {run.question}", ""])
    return lines


def render_markdown(
    project: Project,
    sources: list[Source],
    run: DebateRun | None,
    messages: list[DebateMessage],
) -> bytes:
    lines = _header_lines(project, run)
    verdict_lines = _verdict_lines(run)
    if verdict_lines:
        lines.append("## Debate verdict")
        lines.append("")
        lines.extend(verdict_lines)

    if messages:
        lines.append("## Debate transcript")
        lines.append("")
        current_round = None
        for message in messages:
            if message.round != current_round:
                current_round = message.round
                lines.extend([f"### Round {current_round}", ""])
            lines.extend([f"**Agent {message.agent_index + 1} — {message.role}**", ""])
            lines.extend([message.content, ""])
        lines.append("")

    lines.append("## References")
    lines.append("")
    references = _references(sources)
    if references:
        lines.extend(f"- {reference}" for reference in references)
    else:
        lines.append("_No sources were recorded._")
    lines.append("")
    return ("\n".join(lines)).encode("utf-8")


def _inline_html(value: str) -> str:
    escaped = escape(value)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<em>\1</em>", escaped)
    return escaped


def render_html(
    project: Project,
    sources: list[Source],
    run: DebateRun | None,
    messages: list[DebateMessage],
) -> bytes:
    parts: list[str] = [
        "<!doctype html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        f"<title>{escape(project.title)}</title>",
        "<style>",
        "body{font-family:Georgia,serif;max-width:760px;margin:3rem auto;padding:0 1.25rem;"
        "line-height:1.6;color:#1f2937}h1,h2,h3{font-family:system-ui,sans-serif;"
        "line-height:1.25}h1{font-size:2rem}h2{margin-top:2.5rem;border-top:1px solid #e5e7eb;"
        "padding-top:1.5rem}blockquote{border-left:3px solid #d1d5db;margin-left:0;"
        "padding-left:1rem;color:#4b5563}li{margin:.35rem 0}footer{margin-top:3rem;"
        "color:#6b7280;font-size:.85rem}",
        "</style>",
        "</head>",
        "<body>",
        f"<h1>{escape(project.title)}</h1>",
    ]
    if project.research_question:
        parts.append(f"<p><strong>Research question:</strong> {escape(project.research_question)}</p>")
    if project.subject:
        parts.append(f"<p><strong>Subject:</strong> {escape(project.subject)}</p>")
    parts.append(f"<p><strong>Generated:</strong> {date.today().isoformat()}</p>")
    if run:
        parts.append(f"<p><strong>Debate question:</strong> {escape(run.question)}</p>")

    if run and run.verdict:
        verdict = run.verdict
        parts.append("<h2>Debate verdict</h2>")
        parts.append(
            f"<p><strong>Verdict:</strong> "
            f"{escape(str(verdict.get('verdict', '')).replace('_', ' ').title())}<br>"
            f"<strong>Confidence:</strong> "
            f"{round(float(verdict.get('confidence') or 0) * 100)}%</p>"
        )
        parts.append(f"<p>{_inline_html(str(verdict.get('summary') or ''))}</p>")
        for key, label in [
            ("agreements", "Agreements"),
            ("disagreements", "Disagreements"),
            ("evidence_gaps", "Evidence gaps"),
            ("what_would_change", "What would change the verdict"),
        ]:
            items = verdict.get(key) or []
            if items:
                parts.append(f"<h3>{label}</h3><ul>")
                parts.extend(f"<li>{_inline_html(str(item))}</li>" for item in items)
                parts.append("</ul>")
        if verdict.get("dissent"):
            parts.append("<h3>Dissent</h3>")
            parts.append(f"<blockquote>{_inline_html(str(verdict['dissent']))}</blockquote>")

    if messages:
        parts.append("<h2>Debate transcript</h2>")
        current_round = None
        for message in messages:
            if message.round != current_round:
                current_round = message.round
                parts.append(f"<h3>Round {message.round}</h3>")
            parts.append(
                f"<h4>Agent {message.agent_index + 1} — {escape(message.role)}</h4>"
            )
            for paragraph in message.content.split("\n\n"):
                if paragraph.strip():
                    parts.append(f"<p>{_inline_html(paragraph.strip())}</p>")

    parts.append("<h2>References</h2>")
    references = _references(sources)
    if references:
        parts.append("<ul>")
        parts.extend(f"<li>{_inline_html(reference)}</li>" for reference in references)
        parts.append("</ul>")
    else:
        parts.append("<p><em>No sources were recorded.</em></p>")
    parts.append("<footer>Generated by AI Researcher. Verify citations before submission.</footer>")
    parts.append("</body></html>")
    return ("\n".join(parts)).encode("utf-8")


def _add_markdown_runs(paragraph, text: str) -> None:
    for index, part in enumerate(re.split(r"(\*\*.+?\*\*|\*.+?\*)", text)):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            run = paragraph.add_run(part[2:-2])
            run.bold = True
        elif part.startswith("*") and part.endswith("*"):
            run = paragraph.add_run(part[1:-1])
            run.italic = True
        else:
            paragraph.add_run(part)


def render_docx(
    project: Project,
    sources: list[Source],
    run: DebateRun | None,
    messages: list[DebateMessage],
) -> bytes:
    document = DocxDocument()
    styles = document.styles
    normal = styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)

    document.add_heading(project.title, level=1)
    if project.research_question:
        paragraph = document.add_paragraph()
        paragraph.add_run("Research question: ").bold = True
        paragraph.add_run(project.research_question)
    if project.subject:
        paragraph = document.add_paragraph()
        paragraph.add_run("Subject: ").bold = True
        paragraph.add_run(project.subject)
    document.add_paragraph(f"Generated: {date.today().isoformat()}")
    if run:
        paragraph = document.add_paragraph()
        paragraph.add_run("Debate question: ").bold = True
        paragraph.add_run(run.question)

    if run and run.verdict:
        verdict = run.verdict
        document.add_heading("Debate verdict", level=2)
        paragraph = document.add_paragraph()
        paragraph.add_run("Verdict: ").bold = True
        paragraph.add_run(str(verdict.get("verdict", "")).replace("_", " ").title())
        paragraph = document.add_paragraph()
        paragraph.add_run("Confidence: ").bold = True
        paragraph.add_run(f"{round(float(verdict.get('confidence') or 0) * 100)}%")
        document.add_paragraph(str(verdict.get("summary") or ""))
        for key, label in [
            ("agreements", "Agreements"),
            ("disagreements", "Disagreements"),
            ("evidence_gaps", "Evidence gaps"),
            ("what_would_change", "What would change the verdict"),
        ]:
            items = verdict.get(key) or []
            if items:
                document.add_heading(label, level=3)
                for item in items:
                    document.add_paragraph(str(item), style="List Bullet")
        if verdict.get("dissent"):
            document.add_heading("Dissent", level=3)
            document.add_paragraph(str(verdict["dissent"]), style="Intense Quote")

    if messages:
        document.add_heading("Debate transcript", level=2)
        current_round = None
        for message in messages:
            if message.round != current_round:
                current_round = message.round
                document.add_heading(f"Round {message.round}", level=3)
            document.add_paragraph().add_run(
                f"Agent {message.agent_index + 1} — {message.role}"
            ).bold = True
            for block in message.content.split("\n\n"):
                if block.strip():
                    document.add_paragraph(block.strip())

    document.add_heading("References", level=2)
    references = _references(sources)
    if references:
        for reference in references:
            paragraph = document.add_paragraph(style="List Bullet")
            _add_markdown_runs(paragraph, reference)
    else:
        document.add_paragraph("No sources were recorded.")

    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def export_report(
    project: Project,
    sources: list[Source],
    run: DebateRun | None,
    messages: list[DebateMessage],
    fmt: str,
) -> ExportResult:
    base = _safe_filename(project.title)
    if fmt == "html":
        return ExportResult(render_html(project, sources, run, messages), "text/html", f"{base}.html")
    if fmt == "docx":
        return ExportResult(
            render_docx(project, sources, run, messages),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            f"{base}.docx",
        )
    if fmt == "bibtex":
        return ExportResult(_render_bibtex(sources), "application/x-bibtex", f"{base}.bib")
    return ExportResult(render_markdown(project, sources, run, messages), "text/markdown", f"{base}.md")


def _render_bibtex(sources: list[Source]) -> bytes:
    entries: list[str] = []
    for source in sources:
        first = (source.authors or [{}])[0]
        key_base = re.sub(r"[^A-Za-z]", "", str(first.get("family") or "source")).lower()
        year = source.year or "nd"
        key = f"{key_base or 'source'}{year}"
        authors = " and ".join(
            f"{author.get('family', '')}, {author.get('given', '')}".strip(", ")
            for author in source.authors or []
        )
        entry_type = "article" if source.source_type == "journal_article" else "misc"
        fields = {
            "title": source.title,
            "author": authors,
            "year": str(source.year or ""),
            "journal": source.venue or "",
            "doi": source.doi or "",
            "url": source.url or "",
        }
        body = ",\n".join(
            f"  {name} = {{{value}}}" for name, value in fields.items() if value
        )
        entries.append(f"@{entry_type}{{{key},\n{body}\n}}")
    return ("\n\n".join(entries) + "\n").encode("utf-8")
