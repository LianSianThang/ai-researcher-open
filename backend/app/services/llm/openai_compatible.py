from __future__ import annotations

import httpx

from app.core.errors import AppError, upstream_error
from app.services.llm.types import ChatMessage, LLMResult


class OpenAICompatibleProvider:
    def __init__(
        self,
        *,
        api_key: str | None,
        base_url: str,
        model: str,
        name: str = "openai",
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.name = name

    async def chat(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.2,
        max_tokens: int | None = None,
        json_mode: bool = False,
    ) -> LLMResult:
        headers = {"content-type": "application/json"}
        if self.api_key:
            headers["authorization"] = f"Bearer {self.api_key}"

        payload: dict = {
            "model": self.model,
            "messages": [
                {"role": message.role, "content": message.content} for message in messages
            ],
            "temperature": temperature,
        }
        if max_tokens:
            payload["max_tokens"] = max_tokens
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(120.0)) as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions", headers=headers, json=payload
                )
        except httpx.TimeoutException as exc:
            raise upstream_error("LLM request timed out") from exc
        except httpx.HTTPError as exc:
            raise upstream_error(f"Could not reach the LLM provider: {exc}") from exc

        try:
            data = response.json()
        except ValueError as exc:
            raise upstream_error("LLM returned a non-JSON response") from exc

        if response.status_code >= 400:
            if response.status_code in {401, 403}:
                raise AppError(
                    401,
                    "LLM_AUTH_FAILED",
                    "The API key was rejected by the provider",
                )
            message = (data.get("error") or {}).get("message") if isinstance(data, dict) else None
            raise upstream_error(message or f"LLM request failed with HTTP {response.status_code}")

        choices = data.get("choices") or []
        text = ((choices[0] if choices else {}).get("message") or {}).get("content")
        if not text:
            raise upstream_error("LLM returned an empty response")

        usage = data.get("usage") or {}
        return LLMResult(
            text=text,
            provider=self.name,
            model=self.model,
            prompt_tokens=int(usage.get("prompt_tokens") or 0),
            completion_tokens=int(usage.get("completion_tokens") or 0),
            raw=data,
        )
