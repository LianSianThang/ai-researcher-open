from __future__ import annotations

import pytest

from app.core.config import Settings


def test_local_mode_generates_and_reuses_secrets(tmp_path) -> None:
    data_dir = tmp_path / "local-keys"
    first = Settings(environment="production", local_mode=True, data_dir=data_dir)

    secrets_file = data_dir / "secrets.json"
    assert secrets_file.is_file()
    assert len(first.jwt_secret) >= 32
    assert len(first.app_encryption_key) == 64

    second = Settings(environment="production", local_mode=True, data_dir=data_dir)
    assert second.jwt_secret == first.jwt_secret
    assert second.app_encryption_key == first.app_encryption_key


def test_production_rejects_development_secrets(tmp_path) -> None:
    with pytest.raises(ValueError):
        Settings(
            environment="production",
            local_mode=False,
            data_dir=tmp_path / "prod",
            jwt_secret="dev-only-change-me-to-a-long-random-string",
            app_encryption_key="0" * 64,
            admin_password="ChangeMe123!",
        )
