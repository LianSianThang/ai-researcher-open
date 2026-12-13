from __future__ import annotations

import time
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.routes import debates as debate_routes
from app.api.routes import sources as source_routes
from app.core.security import utcnow
from app.schemas.sources import SearchResultResponse
from app.services import jobs as jobs_service
from app.services.search.aggregate import AggregateResult

from .conftest import ADMIN_PASSWORD


def create_source(
    client: TestClient,
    headers: dict[str, str],
    project_id: str,
    title: str = "Sleep duration and academic performance",
    doi: str = "10.1016/j.sleep.2020.01.001",
) -> dict[str, Any]:
    response = client.post(
        f"/api/projects/{project_id}/sources",
        headers=headers,
        json={
            "title": title,
            "authors": [{"family": "Smith", "given": "Jane"}],
            "year": 2020,
            "doi": doi,
            "venue": "Journal of Sleep Research",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_health_and_security_headers(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "0.1.0", "localMode": False}
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"


def test_admin_dashboard_is_locked_down(client: TestClient) -> None:
    response = client.get("/admin")
    assert response.status_code == 200
    assert "Admin sign in" in response.text
    csp = response.headers["content-security-policy"]
    assert csp.startswith("default-src 'none'")
    assert "script-src 'nonce-" in csp
    nonce = csp.split("script-src 'nonce-", 1)[1].split("'", 1)[0]
    assert f'<script nonce="{nonce}">' in response.text
    assert "research questions, abstracts, full text" in response.text


def test_auth_flow(client: TestClient) -> None:
    register = client.post(
        "/api/auth/register",
        json={
            "email": "flow@test.example",
            "password": "FlowPass123!",
            "name": "Flow User",
        },
    )
    assert register.status_code == 201, register.text
    data = register.json()
    assert data["user"]["role"] == "user"
    assert data["tokenType"] == "bearer"
    headers = {"authorization": f"Bearer {data['accessToken']}"}

    duplicate = client.post(
        "/api/auth/register",
        json={
            "email": "flow@test.example",
            "password": "FlowPass123!",
            "name": "Again",
        },
    )
    assert duplicate.status_code == 409

    wrong = client.post(
        "/api/auth/login",
        json={"email": "flow@test.example", "password": "not-the-password"},
    )
    assert wrong.status_code == 401

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "flow@test.example"
    assert me.json()["localMode"] is False

    refreshed = client.post(
        "/api/auth/refresh", json={"refreshToken": data["refreshToken"]}
    )
    assert refreshed.status_code == 200, refreshed.text
    assert refreshed.json()["accessToken"] != data["accessToken"]

    reused = client.post(
        "/api/auth/refresh", json={"refreshToken": data["refreshToken"]}
    )
    assert reused.status_code == 401

    logout = client.post(
        "/api/auth/logout", json={"refreshToken": refreshed.json()["refreshToken"]}
    )
    assert logout.status_code == 200


def test_me_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/auth/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


def test_project_crud_and_ownership(
    client: TestClient,
    user_headers: dict[str, str],
    project: dict[str, Any],
) -> None:
    assert project["title"] == "Sleep and academic performance"
    assert project["settings"]["debaterCount"] == 4
    assert project["settings"]["minSources"] == 10
    assert project["settings"]["debateRounds"] == 2

    renamed = client.patch(
        f"/api/projects/{project['id']}",
        headers=user_headers,
        json={
            "title": "Sleep, grades and memory",
            "settings": {"minSources": 5, "debaterCount": 2, "debateRounds": 3},
        },
    )
    assert renamed.status_code == 200, renamed.text
    body = renamed.json()
    assert body["title"] == "Sleep, grades and memory"
    assert body["settings"]["minSources"] == 5
    assert body["settings"]["outputGenre"] == "literature_review"

    listed = client.get("/api/projects?status=all", headers=user_headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    invalid = client.patch(
        f"/api/projects/{project['id']}",
        headers=user_headers,
        json={"settings": {"debaterCount": 9}},
    )
    assert invalid.status_code == 400
    assert invalid.json()["error"]["code"] == "VALIDATION_ERROR"

    second = client.post(
        "/api/auth/register",
        json={
            "email": "other@test.example",
            "password": "OtherPass123!",
            "name": "Other",
        },
    ).json()
    other_headers = {"authorization": f"Bearer {second['accessToken']}"}
    assert client.get(f"/api/projects/{project['id']}", headers=other_headers).status_code == 404

    deleted = client.delete(f"/api/projects/{project['id']}", headers=user_headers)
    assert deleted.status_code == 200
    assert client.get(f"/api/projects/{project['id']}", headers=user_headers).status_code == 404


def test_source_crud_and_duplicate_doi(
    client: TestClient,
    user_headers: dict[str, str],
    project: dict[str, Any],
) -> None:
    source = create_source(client, user_headers, project["id"])
    assert source["title"] == "Sleep duration and academic performance"
    assert source["hasFullText"] is False
    assert source["chunkCount"] == 0

    duplicate = client.post(
        f"/api/projects/{project['id']}/sources",
        headers=user_headers,
        json={"title": "Duplicate", "doi": "https://doi.org/10.1016/j.sleep.2020.01.001"},
    )
    assert duplicate.status_code == 409

    listed = client.get(f"/api/projects/{project['id']}/sources", headers=user_headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["doi"] == "10.1016/j.sleep.2020.01.001"

    fetched = client.get(
        f"/api/projects/{project['id']}/sources/{source['id']}", headers=user_headers
    )
    assert fetched.status_code == 200

    removed = client.delete(
        f"/api/projects/{project['id']}/sources/{source['id']}", headers=user_headers
    )
    assert removed.status_code == 200
    assert (
        client.get(f"/api/projects/{project['id']}/sources", headers=user_headers).json()[
            "total"
        ]
        == 0
    )


def test_source_search_aggregation(
    client: TestClient,
    user_headers: dict[str, str],
    project: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_search(
        query: str,
        *,
        limit: int = 10,
        providers: list[str] | None = None,
        context: object = None,
    ) -> AggregateResult:
        assert query == "sleep and memory"
        assert limit == 10
        return AggregateResult(
            query=query,
            results=[
                SearchResultResponse(
                    title="Sleep consolidates memory",
                    authors=[{"family": "Walker", "given": "Matthew"}],
                    year=2019,
                    doi="10.1126/science.aav0000",
                    provider="openalex",
                )
            ],
        )

    monkeypatch.setattr(source_routes, "aggregate_search", fake_search)
    response = client.post(
        f"/api/projects/{project['id']}/sources/search",
        headers=user_headers,
        json={"query": "sleep and memory", "limit": 10},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["query"] == "sleep and memory"
    assert body["results"][0]["doi"] == "10.1126/science.aav0000"
    assert body["results"][0]["authors"][0]["family"] == "Walker"


def test_api_key_lifecycle_hides_secret(
    client: TestClient, user_headers: dict[str, str]
) -> None:
    created = client.post(
        "/api/keys",
        headers=user_headers,
        json={
            "provider": "openai",
            "label": "Personal OpenAI",
            "apiKey": "sk-test-1234567890",
            "model": "gpt-4o-mini",
        },
    )
    assert created.status_code == 201, created.text
    key = created.json()
    assert key["maskedKey"].endswith("7890")
    assert "apiKey" not in key
    assert "encryptedKey" not in key

    listed = client.get("/api/keys", headers=user_headers)
    assert listed.status_code == 200
    assert listed.json()["items"][0]["label"] == "Personal OpenAI"

    deleted = client.delete(f"/api/keys/{key['id']}", headers=user_headers)
    assert deleted.status_code == 200
    assert client.get("/api/keys", headers=user_headers).json()["items"] == []


def test_debate_requires_an_llm_key(
    client: TestClient,
    user_headers: dict[str, str],
    project: dict[str, Any],
) -> None:
    response = client.post(
        f"/api/projects/{project['id']}/debates",
        headers=user_headers,
        json={"question": "Does sleep improve grades?"},
    )
    assert response.status_code == 402
    assert response.json()["error"]["code"] == "LLM_KEY_REQUIRED"


def test_debate_job_lifecycle(
    client: TestClient,
    user_headers: dict[str, str],
    project: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_run_debate(
        session: Any,
        *,
        run: Any,
        project: Any,
        user: Any,
        llm: Any,
        embedder: Any = None,
    ) -> Any:
        run.status = "completed"
        run.verdict = {
            "verdict": "supported",
            "confidence": 0.82,
            "summary": "The evidence supports a positive association.",
            "agreements": ["Sleep supports memory consolidation."],
            "disagreements": ["Effect sizes vary."],
            "evidenceGaps": ["Few randomised trials."],
            "dissent": "",
            "whatWouldChange": ["A large null trial."],
        }
        run.completed_at = utcnow()
        session.commit()
        return run

    fake_provider = SimpleNamespace(provider=SimpleNamespace())
    monkeypatch.setattr(debate_routes, "resolve_llm", lambda *args, **kwargs: fake_provider)
    monkeypatch.setattr(jobs_service, "run_debate", fake_run_debate)
    monkeypatch.setattr(jobs_service, "resolve_llm", lambda *args, **kwargs: fake_provider)
    monkeypatch.setattr(jobs_service, "resolve_embedder", lambda *args, **kwargs: None)

    create_source(client, user_headers, project["id"])

    created = client.post(
        f"/api/projects/{project['id']}/debates",
        headers=user_headers,
        json={"question": "Does sleep improve grades?"},
    )
    assert created.status_code == 202, created.text
    payload = created.json()
    assert payload["status"] == "queued"

    job: dict[str, Any] = {}
    deadline = time.time() + 10
    while time.time() < deadline:
        job = client.get(f"/api/jobs/{payload['jobId']}", headers=user_headers).json()
        if job["status"] in {"completed", "failed"}:
            break
        time.sleep(0.05)

    assert job["status"] == "completed", job
    detail = client.get(f"/api/debates/{payload['runId']}", headers=user_headers)
    assert detail.status_code == 200
    body = detail.json()
    assert body["status"] == "completed"
    assert body["verdict"]["verdict"] == "supported"
    assert body["job"]["status"] == "completed"

    markdown = client.get(
        f"/api/projects/{project['id']}/export?format=md", headers=user_headers
    )
    assert markdown.status_code == 200
    assert "Sleep and academic performance" in markdown.text
    assert "Verdict" in markdown.text

    bibtex = client.get(
        f"/api/projects/{project['id']}/export?format=bibtex", headers=user_headers
    )
    assert bibtex.status_code == 200
    assert bibtex.text.startswith("@")


def test_admin_privacy_and_access_control(
    client: TestClient,
    settings: Any,
    admin_headers: dict[str, str],
    user_headers: dict[str, str],
    project: dict[str, Any],
) -> None:
    create_source(client, user_headers, project["id"])

    assert client.get("/api/admin/stats", headers=user_headers).status_code == 403
    stats = client.get("/api/admin/stats", headers=admin_headers)
    assert stats.status_code == 200
    assert set(stats.json()) == {
        "users",
        "projects",
        "sources",
        "documents",
        "debates",
        "jobsQueued",
        "jobsRunning",
        "jobsFailed",
    }

    users = client.get("/api/admin/users", headers=admin_headers).json()
    user_item = next(item for item in users["items"] if item["email"] == "researcher@test.example")
    assert set(user_item) == {
        "id",
        "name",
        "email",
        "plan",
        "status",
        "projectCount",
        "createdAt",
    }

    projects = client.get("/api/admin/projects", headers=admin_headers).json()
    assert set(projects["items"][0]) == {
        "id",
        "title",
        "ownerEmail",
        "sourceCount",
        "debateCount",
        "createdAt",
    }
    serialized = str(projects)
    assert "Does sleep" not in serialized
    assert "researchQuestion" not in serialized

    sources = client.get("/api/admin/sources", headers=admin_headers).json()
    assert set(sources["items"][0]) == {
        "id",
        "title",
        "year",
        "sourceType",
        "projectTitle",
        "createdAt",
    }
    assert "abstract" not in str(sources)

    self_suspend = client.patch(
        f"/api/admin/users/{client.get('/api/auth/me', headers=admin_headers).json()['user']['id']}",
        headers=admin_headers,
        json={"status": "suspended"},
    )
    assert self_suspend.status_code == 400

    suspended = client.patch(
        f"/api/admin/users/{user_item['id']}",
        headers=admin_headers,
        json={"status": "suspended"},
    )
    assert suspended.status_code == 200
    blocked = client.post(
        "/api/auth/login",
        json={"email": "researcher@test.example", "password": "UserPass123!"},
    )
    assert blocked.status_code == 401
    assert ADMIN_PASSWORD
