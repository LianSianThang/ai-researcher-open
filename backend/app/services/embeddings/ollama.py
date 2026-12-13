from __future__ import annotations

import httpx

from app.core.errors import upstream_error


class OllamaEmbeddingProvider:
    name = "ollama"

    def __init__(self, *, base_url: str = "http://127.0.0.1:11434", model: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        async with httpx.AsyncClient(timeout=httpx.Timeout(120.0)) as client:
            response = await client.post(
                f"{self.base_url}/api/embed",
                json={"model": self.model, "input": texts},
            )
        try:
            data = response.json()
        except ValueError as exc:
            raise upstream_error("Ollama returned non-JSON embeddings") from exc
        if response.status_code >= 400:
            raise upstream_error(
                data.get("error") or f"Ollama embedding request failed with HTTP {response.status_code}"
            )
        embeddings = data.get("embeddings")
        if not isinstance(embeddings, list) or len(embeddings) != len(texts):
            raise upstream_error("Ollama returned a different number of vectors")
        return embeddings
