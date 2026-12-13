from __future__ import annotations

from collections.abc import Iterator

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import forbidden, unauthorized
from app.core.security import decode_access_token
from app.db.models import User

bearer = HTTPBearer(auto_error=False)
LOCAL_EMAIL = "local@ai-researcher.local"


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_db(request: Request) -> Iterator[Session]:
    session = request.app.state.session_factory()
    try:
        yield session
    finally:
        session.close()


def get_optional_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    session: Session = Depends(get_db),
) -> User | None:
    settings: Settings = request.app.state.settings
    if settings.local_mode:
        user = session.scalar(select(User).where(User.email == LOCAL_EMAIL))
        if user is None:
            raise unauthorized("Local account is not available")
        return user

    if credentials is None:
        return None
    try:
        payload = decode_access_token(credentials.credentials, settings)
    except jwt.PyJWTError as exc:
        raise unauthorized("Invalid or expired access token") from exc

    user = session.get(User, payload.get("sub"))
    if user is None or user.status != "active":
        raise unauthorized("Account is not active")
    return user


def get_current_user(
    user: User | None = Depends(get_optional_user),
) -> User:
    if user is None:
        raise unauthorized()
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise forbidden("Administrator access is required")
    return user
