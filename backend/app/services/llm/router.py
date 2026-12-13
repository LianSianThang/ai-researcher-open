from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError, bad_request
from app.core.security import decrypt_secret
from app.db.models import ApiKey, UsageEvent, User
from app.services.llm.anthropic import AnthropicProvider
from app.services.llm.ollama import OllamaProvider
from app.services.llm.openai_compatible import OpenAICompatibleProvider
from app.services.llm.types import LLMProvider, LLMResult

DEFAULT_MODELS = {
    "openai": "gpt-4o-mini",
    "anthropic": "claude-3-5-haiku-latest",
    "ollama": "llama3.1:8b",
    "custom": "",
}

DEFAULT_BASE_URLS = {
    "openai": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com",
    "ollama": "http://127.0.0.1:11434",
}


@dataclass
class ResolvedLLM:
    provider: LLMProvider
    source: str
    api_key_id: str | None = None


def mask_key_hint(value: str) -> str:
    if len(value) <= 4:
        return "••••"
    return f"••••{value[-4:]}"


def validate_base_url(value: str | None, *, provider: str, settings: Settings) -> str | None:
    if not value:
        return None
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise bad_request("Base URL must be a valid http(s) URL")
    if parsed.username or parsed.password:
        raise bad_request("Base URL must not contain credentials")

    host = parsed.hostname.lower()
    local_hosts = {"localhost", "127.0.0.1", "::1"}
    private_prefixes = ("10.", "192.168.", "169.254.", "172.16.", "172.17.", "172.18.")
    is_private = host in local_hosts or host.startswith(private_prefixes)
    if is_private and not settings.local_mode:
        if provider != "ollama" or host not in local_hosts:
            raise bad_request(
                "Private network addresses are not allowed for LLM base URLs outside local mode"
            )
    return value.rstrip("/")


def load_api_key(session: Session, user_id: str, api_key_id: str | None) -> ApiKey | None:
    if api_key_id:
        return session.scalar(
            select(ApiKey).where(ApiKey.id == api_key_id, ApiKey.user_id == user_id)
        )
    return session.scalar(
        select(ApiKey).where(ApiKey.user_id == user_id).order_by(ApiKey.created_at.asc()).limit(1)
    )


def build_provider(
    session: Session,
    settings: Settings,
    api_key: ApiKey,
    model_override: str | None,
) -> LLMProvider:
    secret = decrypt_secret(api_key.encrypted_key, api_key.key_iv, settings.app_encryption_key)
    model = (model_override or api_key.model or DEFAULT_MODELS.get(api_key.provider, "")).strip()
    if not model:
        raise bad_request("A model name is required for this provider")

    base_url = validate_base_url(
        api_key.base_url or DEFAULT_BASE_URLS.get(api_key.provider),
        provider=api_key.provider,
        settings=settings,
    )
    if not base_url:
        raise bad_request("A base URL is required for this provider")

    if api_key.provider == "anthropic":
        return AnthropicProvider(api_key=secret, base_url=base_url, model=model)
    if api_key.provider == "ollama":
        return OllamaProvider(base_url=base_url, model=model)
    return OpenAICompatibleProvider(
        api_key=secret,
        base_url=base_url,
        model=model,
        name=api_key.provider if api_key.provider == "custom" else "openai",
    )


def resolve_llm(
    session: Session,
    settings: Settings,
    user: User,
    *,
    api_key_id: str | None = None,
    model: str | None = None,
) -> ResolvedLLM:
    api_key = load_api_key(session, user.id, api_key_id)
    if api_key:
        return ResolvedLLM(
            provider=build_provider(session, settings, api_key, model),
            source="user",
            api_key_id=api_key.id,
        )

    if settings.platform_openai_api_key and (
        user.plan != "free" or settings.platform_key_allow_free
    ):
        return ResolvedLLM(
            provider=OpenAICompatibleProvider(
                api_key=settings.platform_openai_api_key,
                base_url=settings.platform_openai_base_url,
                model=model or settings.platform_openai_model,
                name="platform",
            ),
            source="platform",
        )

    if user.plan == "free" and not settings.platform_key_allow_free:
        raise AppError(
            402,
            "LLM_KEY_REQUIRED",
            "Add your own API key in Settings, or upgrade to a paid plan to use the hosted model.",
            {"reason": "free_plan_requires_byok"},
        )
    raise AppError(
        402,
        "LLM_KEY_REQUIRED",
        "No LLM provider is configured. Add an API key or run a local Ollama model.",
    )


def estimate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    normalized = model.lower()
    input_per_million = 0.5
    output_per_million = 1.5
    if "gpt-4o-mini" in normalized:
        input_per_million, output_per_million = 0.15, 0.6
    elif "gpt-4o" in normalized:
        input_per_million, output_per_million = 2.5, 10.0
    elif "claude" in normalized and "haiku" in normalized:
        input_per_million, output_per_million = 0.8, 4.0
    elif "claude" in normalized and "sonnet" in normalized:
        input_per_million, output_per_million = 3.0, 15.0
    return (
        prompt_tokens / 1_000_000 * input_per_million
        + completion_tokens / 1_000_000 * output_per_million
    )


def record_usage(
    session: Session,
    user_id: str,
    project_id: str | None,
    result: LLMResult,
) -> None:
    session.add(
        UsageEvent(
            user_id=user_id,
            project_id=project_id,
            provider=result.provider,
            model=result.model,
            prompt_tokens=max(0, result.prompt_tokens),
            completion_tokens=max(0, result.completion_tokens),
            estimated_cost=estimate_cost(
                result.model, max(0, result.prompt_tokens), max(0, result.completion_tokens)
            ),
        )
    )
