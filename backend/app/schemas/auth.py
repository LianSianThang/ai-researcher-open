from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import EmailStr, Field

from app.schemas.common import APIModel


class RegisterRequest(APIModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=200)
    name: str = Field(min_length=1, max_length=120)


class LoginRequest(APIModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class RefreshRequest(APIModel):
    refresh_token: str = Field(min_length=10)


class LogoutRequest(APIModel):
    refresh_token: str = Field(min_length=10)


class TokenResponse(APIModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class UserResponse(APIModel):
    id: str
    email: str
    name: str
    role: Literal["user", "admin"]
    plan: Literal["free", "pro", "team"]
    status: Literal["active", "suspended"]
    created_at: datetime


class ApiKeyCreateRequest(APIModel):
    provider: Literal["openai", "anthropic", "ollama", "custom"]
    label: str = Field(min_length=1, max_length=80)
    api_key: str = Field(min_length=1, max_length=500)
    base_url: str | None = Field(default=None, max_length=500)
    model: str | None = Field(default=None, max_length=120)


class ApiKeyResponse(APIModel):
    id: str
    provider: str
    label: str
    base_url: str | None
    model: str | None
    masked_key: str
    created_at: datetime
    last_used_at: datetime | None


class ApiKeyListResponse(APIModel):
    items: list[ApiKeyResponse]


class AuthResponse(TokenResponse):
    user: UserResponse


class MeResponse(APIModel):
    user: UserResponse
    local_mode: bool = False
