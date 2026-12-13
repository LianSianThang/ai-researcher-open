from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import decrypt_secret
from app.db.models import ApiKey, User
from app.services.embeddings.hash import HashEmbeddingProvider
from app.services.embeddings.ollama import OllamaEmbeddingProvider
from app.services.embeddings.openai import OpenAIEmbeddingProvider
from app.services.embeddings.types import EmbeddingProvider
from app.services.llm.router import DEFAULT_BASE_URLS, load_api_key, validate_base_url


def resolve_embedder(
    session: Session,
    settings: Settings,
    user: User,
    *,
    api_key_id: str | None = None,
) -> EmbeddingProvider | None:
    if settings.embeddings_mode == "off":
        return None
    if settings.embeddings_mode == "hash":
        return HashEmbeddingProvider()

    api_key = load_api_key(session, user.id, api_key_id)
    if api_key is None:
        if settings.platform_openai_api_key and (
            user.plan != "free" or settings.platform_key_allow_free
        ):
            return OpenAIEmbeddingProvider(
                api_key=settings.platform_openai_api_key,
                base_url=settings.platform_openai_base_url,
                model=settings.embedding_model,
                name="platform",
            )
        return HashEmbeddingProvider()

    secret = decrypt_secret(api_key.encrypted_key, api_key.key_iv, settings.app_encryption_key)
    base_url = validate_base_url(
        api_key.base_url or DEFAULT_BASE_URLS.get(api_key.provider),
        provider=api_key.provider,
        settings=settings,
    )
    if not base_url:
        return HashEmbeddingProvider()

    if api_key.provider == "ollama":
        return OllamaEmbeddingProvider(
            base_url=base_url,
            model=settings.ollama_embedding_model,
        )
    if api_key.provider in {"openai", "custom"}:
        return OpenAIEmbeddingProvider(
            api_key=secret,
            base_url=base_url,
            model=settings.embedding_model,
            name=api_key.provider,
        )
    return HashEmbeddingProvider()


def resolve_embedder_for_user(
    session: Session,
    settings: Settings,
    user_id: str,
) -> EmbeddingProvider | None:
    user = session.get(User, user_id)
    if user is None:
        return None
    return resolve_embedder(session, settings, user)
