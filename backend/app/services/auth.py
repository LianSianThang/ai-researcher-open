from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import unauthorized
from app.core.security import (
    REFRESH_TOKEN_DAYS,
    create_access_token,
    create_refresh_token,
    hash_refresh_token,
    utcnow,
)
from app.db.models import RefreshToken, User
from app.schemas.auth import TokenResponse


def issue_tokens(session: Session, user: User, settings: Settings) -> TokenResponse:
    access = create_access_token(user.id, user.email, user.role, settings)
    refresh = create_refresh_token()
    session.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_refresh_token(refresh),
            expires_at=utcnow() + timedelta(days=REFRESH_TOKEN_DAYS),
        )
    )
    return TokenResponse(access_token=access, refresh_token=refresh)


def rotate_refresh_token(
    session: Session, token: str, settings: Settings
) -> tuple[TokenResponse, User]:
    row = session.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(token))
    )
    if row is None or row.revoked_at is not None:
        raise unauthorized("Invalid refresh token")
    expires = row.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=utcnow().tzinfo)
    if expires <= utcnow():
        raise unauthorized("Refresh token expired")

    row.revoked_at = utcnow()
    user = session.get(User, row.user_id)
    if user is None or user.status != "active":
        raise unauthorized("Account is not active")
    tokens = issue_tokens(session, user, settings)
    session.commit()
    return tokens, user


def revoke_refresh_token(session: Session, token: str) -> None:
    row = session.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(token))
    )
    if row is not None and row.revoked_at is None:
        row.revoked_at = utcnow()
        session.commit()
