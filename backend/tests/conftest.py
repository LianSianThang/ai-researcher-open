from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

ADMIN_PASSWORD = "AdminPass123!"
USER_PASSWORD = "UserPass123!"


@pytest.fixture()
def settings(tmp_path) -> Settings:
    return Settings(
        environment="test",
        data_dir=tmp_path / "data",
        admin_email="admin@test.example",
        admin_password=ADMIN_PASSWORD,
        jwt_secret="test-jwt-secret-that-is-long-enough-to-use",
        app_encryption_key="a1" * 32,
        embeddings_mode="hash",
        cors_origins="http://localhost:5173",
        local_mode=False,
    )


@pytest.fixture()
def client(settings: Settings) -> Iterator[TestClient]:
    application = create_app(settings)
    with TestClient(application) as test_client:
        yield test_client


def bearer(token: str) -> dict[str, str]:
    return {"authorization": f"Bearer {token}"}


@pytest.fixture()
def admin_headers(client: TestClient, settings: Settings) -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        json={"email": settings.admin_email, "password": ADMIN_PASSWORD},
    )
    assert response.status_code == 200, response.text
    return bearer(response.json()["accessToken"])


@pytest.fixture()
def register_user(
    client: TestClient,
) -> Callable[..., tuple[dict[str, Any], dict[str, str]]]:
    def _register(
        email: str = "researcher@test.example",
        name: str = "Researcher",
        password: str = USER_PASSWORD,
    ) -> tuple[dict[str, Any], dict[str, str]]:
        response = client.post(
            "/api/auth/register",
            json={"email": email, "name": name, "password": password},
        )
        assert response.status_code == 201, response.text
        data = response.json()
        return data, bearer(data["accessToken"])

    return _register


@pytest.fixture()
def user_headers(
    register_user: Callable[..., tuple[dict[str, Any], dict[str, str]]],
) -> dict[str, str]:
    _, headers = register_user()
    return headers


@pytest.fixture()
def project(
    client: TestClient, user_headers: dict[str, str]
) -> dict[str, Any]:
    response = client.post(
        "/api/projects",
        headers=user_headers,
        json={
            "title": "Sleep and academic performance",
            "researchQuestion": "How does sleep duration affect academic performance?",
            "subject": "Education",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()
