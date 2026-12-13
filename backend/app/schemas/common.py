from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel

SourceType = Literal[
    "journal_article",
    "book",
    "book_chapter",
    "conference_paper",
    "preprint",
    "report",
    "webpage",
    "thesis",
    "dataset",
    "other",
]
OutputGenre = Literal[
    "essay",
    "literature_review",
    "research_report",
    "debate_brief",
    "annotated_bibliography",
]
ConfidenceLabel = Literal["high", "moderate", "low", "very_low"]
VerdictLabel = Literal[
    "supported",
    "leaning_supported",
    "contested",
    "leaning_opposed",
    "opposed",
    "insufficient",
]


class APIModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )

    @field_validator("*", mode="after")
    @classmethod
    def _assume_utc(cls, value: object) -> object:
        """SQLite returns naive datetime columns; tell clients they are UTC."""
        if isinstance(value, datetime) and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


class Author(APIModel):
    family: str = Field(min_length=1, max_length=120)
    given: str | None = Field(default=None, max_length=120)


class ProjectSettings(APIModel):
    citation_style: Literal["harvard"] = "harvard"
    output_genre: OutputGenre = "literature_review"
    language: Literal["en"] = "en"
    debater_count: int = Field(default=4, ge=2, le=8)
    min_sources: int = Field(default=10, ge=5, le=50)
    debate_rounds: int = Field(default=2, ge=1, le=3)
    auto_search: bool = True
    strict_source_minimum: bool = False
    llm_api_key_id: str | None = None
    llm_model: str | None = Field(default=None, max_length=120)


DEFAULT_PROJECT_SETTINGS = ProjectSettings().model_dump()


class ProjectSettingsPatch(APIModel):
    citation_style: Literal["harvard"] | None = None
    output_genre: OutputGenre | None = None
    language: Literal["en"] | None = None
    debater_count: int | None = Field(default=None, ge=2, le=8)
    min_sources: int | None = Field(default=None, ge=5, le=50)
    debate_rounds: int | None = Field(default=None, ge=1, le=3)
    auto_search: bool | None = None
    strict_source_minimum: bool | None = None
    llm_api_key_id: str | None = None
    llm_model: str | None = Field(default=None, max_length=120)
