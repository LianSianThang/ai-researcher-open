from __future__ import annotations

import math
import re

DIMENSIONS = 384


def _fnv1a(value: str) -> int:
    digest = 0x811C9DC5
    for char in value:
        digest ^= ord(char)
        digest = (digest * 0x01000193) & 0xFFFFFFFF
    return digest


class HashEmbeddingProvider:
    """Offline lexical embedder.

    It is deliberately simple: it keeps the local-first path usable without any
    API key, while SQLite FTS remains the primary keyword retriever. Adding a
    real embedding key upgrades retrieval automatically.
    """

    name = "hash"
    model = "hash-dev-v1"

    async def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            vector = [0.0] * DIMENSIONS
            tokens = [
                token
                for token in re.sub(r"[^a-z0-9\s'-]", " ", text.lower()).split()
                if len(token) > 1
            ]
            for token in tokens:
                vector[_fnv1a(token) % DIMENSIONS] += 1.0
            norm = math.sqrt(sum(value * value for value in vector)) or 1.0
            vectors.append([round(value / norm, 6) for value in vector])
        return vectors
