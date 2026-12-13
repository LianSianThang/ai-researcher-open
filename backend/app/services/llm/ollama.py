from __future__ import annotations

import httpx

from app.core.errors import AppError, upstream_error
from app.services.llm.types import ChatMessage, LLMResult


class OllamaProvider:
    name = "ollama"

    def __init__(self, *, base_url: str, model: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model

    async def chat(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.2,
        max_tokens: int | None = None,
        json_mode: bool = False,
    ) -> LLMResult:
        payload = {
            "model": self.model,
            "messages": [
                {"role": message.role, "content": message.content} for message in messages
            ],
            "stream": False,
            "options": {"temperature": temperature},
        }
        if max_tokens:
            payload["options"]["num_predict"] = max_tokens
        if json_mode:
            payload["format"] = "json"

        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(180.0)) as client:
                response = await client.post(f"{self.base_url}/api/chat", json=payload)
        except httpx.TimeoutException as exc:
            raise upstream_error("Ollama request timed out") from exc
        except httpx.HTTPError as exc:
            raise upstream_error(
                f"Could not reach Ollama at {self.base_url}. Is it running?"
            ) from exc

        try:
            data = response.json()
        except ValueError as exc:
            raise upstream_error("Ollama returned a non-JSON response") from exc

        if response.status_code == 404:
            raise AppError(
                404,
                "LLM_MODEL_NOT_FOUND",
                f'Ollama model "{self.model}" is not installed',
            )
        if response.status_code >= 400:
            raise upstream_error(data.get("error") or f"Ollama request failed with HTTP {response.status_code}")

        text = ((data.get("message") or {}).get("content") or "").strip()
        if not text:
            raise upstream_error("Ollama returned an empty response")

        return LLMResult(
            text=text,
            provider=self.name,
            model=self.model,
            prompt_tokens=int(data.get("prompt_eval_count") or 0),
            completion_tokens=int(data.get("eval_count") or 0),
            raw=data,
        )
