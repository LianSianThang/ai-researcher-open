from __future__ import annotations

import httpx

from app.core.errors import upstream_error


class OpenAIEmbeddingProvider:
    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str,
        name: str = "openai",
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.name = name

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        vectors: list[list[float]] = []
        async with httpx.AsyncClient(timeout=httpx.Timeout(60.0)) as client:
            for offset in range(0, len(texts), 64):
                batch = texts[offset : offset + 64]
                response = await client.post(
                    f"{self.base_url}/embeddings",
                    headers={
                        "content-type": "application/json",
                        "authorization": f"Bearer {self.api_key}",
                    },
                    json={"model": self.model, "input": batch},
                )
                try:
                    data = response.json()
                except ValueError as exc:
                    raise upstream_error("Embedding provider returned non-JSON") from exc
                if response.status_code >= 400:
                    message = (data.get("error") or {}).get("message") if isinstance(data, dict) else None
                    raise upstream_error(
                        message or f"Embedding request failed with HTTP {response.status_code}"
                    )
                batch_vectors = [
                    item["embedding"]
                    for item in data.get("data", [])
                    if isinstance(item.get("embedding"), list)
                ]
                if len(batch_vectors) != len(batch):
                    raise upstream_error(
                        "Embedding provider returned a different number of vectors"
                    )
                vectors.extend(batch_vectors)
        return vectors
