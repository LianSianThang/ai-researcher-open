from __future__ import annotations

import httpx

from app.core.errors import AppError, upstream_error
from app.services.llm.types import ChatMessage, LLMResult


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, *, api_key: str, base_url: str, model: str) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model

    @property
    def endpoint(self) -> str:
        if self.base_url.endswith("/v1"):
            return f"{self.base_url}/messages"
        return f"{self.base_url}/v1/messages"

    async def chat(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.2,
        max_tokens: int | None = None,
        json_mode: bool = False,
    ) -> LLMResult:
        system = "\n\n".join(
            message.content for message in messages if message.role == "system"
        )
        dialogue = [
            {"role": message.role, "content": message.content}
            for message in messages
            if message.role != "system"
        ]

        payload: dict = {
            "model": self.model,
            "max_tokens": max_tokens or 2048,
            "temperature": temperature,
            "messages": dialogue,
        }
        if system:
            payload["system"] = system

        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(120.0)) as client:
                response = await client.post(
                    self.endpoint,
                    headers={
                        "content-type": "application/json",
                        "x-api-key": self.api_key,
                        "anthropic-version": "2023-06-01",
                    },
                    json=payload,
                )
        except httpx.TimeoutException as exc:
            raise upstream_error("Anthropic request timed out") from exc
        except httpx.HTTPError as exc:
            raise upstream_error(f"Could not reach Anthropic: {exc}") from exc

        try:
            data = response.json()
        except ValueError as exc:
            raise upstream_error("Anthropic returned a non-JSON response") from exc

        if response.status_code >= 400:
            if response.status_code in {401, 403}:
                raise AppError(401, "LLM_AUTH_FAILED", "The Anthropic API key was rejected")
            message = (data.get("error") or {}).get("message") if isinstance(data, dict) else None
            raise upstream_error(message or f"Anthropic request failed with HTTP {response.status_code}")

        text = "\n".join(
            block.get("text", "")
            for block in data.get("content", [])
            if block.get("type") == "text"
        ).strip()
        if not text:
            raise upstream_error("Anthropic returned an empty response")

        usage = data.get("usage") or {}
        return LLMResult(
            text=text,
            provider=self.name,
            model=self.model,
            prompt_tokens=int(usage.get("input_tokens") or 0),
            completion_tokens=int(usage.get("output_tokens") or 0),
            raw=data,
        )
