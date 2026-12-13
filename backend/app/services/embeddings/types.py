from __future__ import annotations

from typing import Protocol


class EmbeddingProvider(Protocol):
    name: str
    model: str

    async def embed(self, texts: list[str]) -> list[list[float]]: ...


def to_vector_bytes(vector: list[float]) -> bytes:
    import numpy as np

    return np.asarray(vector, dtype=np.float32).tobytes()


def from_vector_bytes(value: bytes) -> list[float]:
    import numpy as np

    return np.frombuffer(value, dtype=np.float32).tolist()
