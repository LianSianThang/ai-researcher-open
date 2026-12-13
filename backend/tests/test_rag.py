from __future__ import annotations

import asyncio
import hashlib
from typing import Any

import pymupdf
from fastapi.testclient import TestClient

from app.services.rag.indexing import IngestResult, ingest_document


def ingest_text(
    client: TestClient,
    project_id: str,
    source_id: str,
    text: str,
    filename: str = "research-notes.txt",
) -> IngestResult:
    session = client.app.state.session_factory()
    try:
        result = asyncio.run(
            ingest_document(
                session,
                project_id=project_id,
                source_id=source_id,
                text_chunks=[(None, text)],
                sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
                embedder=None,
                filename=filename,
                mime_type="text/plain",
            )
        )
        session.commit()
        return result
    finally:
        session.close()


def create_plain_source(
    client: TestClient,
    headers: dict[str, str],
    project_id: str,
) -> dict[str, Any]:
    response = client.post(
        f"/api/projects/{project_id}/sources",
        headers=headers,
        json={
            "title": "Sleep and academic performance",
            "authors": [{"family": "Smith", "given": "Jane"}],
            "year": 2021,
            "venue": "Journal of Sleep Research",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_extractive_answer_and_recall(
    client: TestClient,
    user_headers: dict[str, str],
    project: dict[str, Any],
) -> None:
    source = create_plain_source(client, user_headers, project["id"])
    ingest_text(
        client,
        project["id"],
        source["id"],
        "University students with longer sleep duration reported higher academic "
        "performance. Sleep consolidates memory and supports attention in lectures.",
    )

    listed = client.get(f"/api/projects/{project['id']}/sources", headers=user_headers)
    item = listed.json()["items"][0]
    assert item["hasFullText"] is True
    assert item["chunkCount"] == 1

    answer = client.post(
        f"/api/projects/{project['id']}/ask",
        headers=user_headers,
        json={"question": "Does sleep improve academic performance?"},
    )
    assert answer.status_code == 200, answer.text
    body = answer.json()
    assert body["mode"] == "extractive"
    assert body["grounded"] is True
    assert body["passages"], body
    assert body["citations"], body
    assert "University students" in body["answer"]
    assert any("language model" in warning for warning in body["warnings"])

    recall = client.get("/api/recall?q=sleep", headers=user_headers)
    assert recall.status_code == 200
    assert recall.json()["items"]
    assert "sleep" in recall.json()["items"][0]["text"].lower()

    stats = client.get("/api/library/stats", headers=user_headers)
    assert stats.status_code == 200
    assert stats.json() == {"projects": 1, "sources": 1, "documents": 1, "chunks": 1}

    library = client.get("/api/library", headers=user_headers)
    assert library.status_code == 200
    assert library.json()["total"] == 1
    assert library.json()["items"][0]["sourceTitle"] == "Sleep and academic performance"


def test_ingest_is_deduplicated(
    client: TestClient,
    user_headers: dict[str, str],
    project: dict[str, Any],
) -> None:
    source = create_plain_source(client, user_headers, project["id"])
    first = ingest_text(client, project["id"], source["id"], "Duplicate content about memory.")
    second = ingest_text(client, project["id"], source["id"], "Duplicate content about memory.")
    assert first.chunk_count == 1
    assert second.deduplicated is True
    assert second.document_id == first.document_id


def test_pdf_upload_and_grounded_answer(
    client: TestClient,
    user_headers: dict[str, str],
    project: dict[str, Any],
) -> None:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text(
        (72, 72),
        "Students who slept eight hours or more had higher grade point averages. "
        "The association remained after controlling for study time.",
        fontsize=11,
    )
    pdf_bytes = document.tobytes()
    document.close()

    upload = client.post(
        f"/api/projects/{project['id']}/sources/upload",
        headers=user_headers,
        files={"file": ("sleep-study.pdf", pdf_bytes, "application/pdf")},
        data={"title": "Sleep study PDF"},
    )
    assert upload.status_code == 201, upload.text
    body = upload.json()
    assert body["source"]["hasFullText"] is True
    assert body["ingest"]["pageCount"] == 1
    assert body["ingest"]["chunkCount"] >= 1

    answer = client.post(
        f"/api/projects/{project['id']}/ask",
        headers=user_headers,
        json={"question": "sleep duration grade point average"},
    )
    assert answer.status_code == 200, answer.text
    assert answer.json()["passages"]
    assert "grade point" in answer.json()["answer"].lower()


def test_export_without_debate(
    client: TestClient,
    user_headers: dict[str, str],
    project: dict[str, Any],
) -> None:
    create_plain_source(client, user_headers, project["id"])
    response = client.get(
        f"/api/projects/{project['id']}/export?format=md", headers=user_headers
    )
    assert response.status_code == 200
    assert "Sleep and academic performance" in response.text
    assert "Smith" in response.text


def test_local_mode_has_no_login(client: TestClient, settings: Any) -> None:
    from app.main import create_app
    from app.core.config import Settings

    local = Settings(
        environment="test",
        data_dir=settings.data_dir.parent / "local-data",
        admin_email="admin@test.example",
        admin_password="AdminPass123!",
        jwt_secret="test-jwt-secret-that-is-long-enough-to-use",
        app_encryption_key="a1" * 32,
        embeddings_mode="hash",
        local_mode=True,
    )
    application = create_app(local)
    with TestClient(application) as local_client:
        me = local_client.get("/api/auth/me")
        assert me.status_code == 200
        assert me.json()["localMode"] is True
        assert me.json()["user"]["email"] == "local@ai-researcher.local"
        projects = local_client.get("/api/projects")
        assert projects.status_code == 200
        created = local_client.post("/api/projects", json={"title": "Offline project"})
        assert created.status_code == 201
