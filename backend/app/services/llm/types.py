from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class ChatMessage:
    role: str
    content: str


@dataclass
class LLMResult:
    text: str
    provider: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    raw: dict | None = field(default=None)


class LLMProvider(Protocol):
    name: str
    model: str

    async def chat(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.2,
        max_tokens: int | None = None,
        json_mode: bool = False,
    ) -> LLMResult: ...


class StaticLLMProvider:
    """Test double used by unit tests and offline demos."""

    name = "static"

    def __init__(self, model: str, response: str) -> None:
        self.model = model
        self.response = response

    async def chat(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.2,
        max_tokens: int | None = None,
        json_mode: bool = False,
    ) -> LLMResult:
        return LLMResult(
            text=self.response,
            provider=self.name,
            model=self.model,
            prompt_tokens=sum(len(message.content) for message in messages) // 4,
            completion_tokens=len(self.response) // 4,
        )
