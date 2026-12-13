from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, get_settings
from app.core.config import Settings
from app.core.errors import conflict, unauthorized
from app.core.security import (
    encrypt_secret,
    hash_password,
    mask_secret,
    verify_password,
)
from app.db.models import ApiKey, User
from app.schemas.auth import (
    ApiKeyCreateRequest,
    ApiKeyListResponse,
    ApiKeyResponse,
    AuthResponse,
    LoginRequest,
    LogoutRequest,
    MeResponse,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.services.audit import audit
from app.services.auth import issue_tokens, revoke_refresh_token, rotate_refresh_token
from app.services.llm.router import validate_base_url

router = APIRouter(tags=["auth"])


def _user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        name=user.name,
        role=user.role,  # type: ignore[arg-type]
        plan=user.plan,  # type: ignore[arg-type]
        status=user.status,  # type: ignore[arg-type]
        created_at=user.created_at,
    )


def _auth_response(session: Session, user: User, settings: Settings) -> AuthResponse:
    tokens = issue_tokens(session, user, settings)
    session.commit()
    return AuthResponse(
        access_token=tokens.access_token,
        refresh_token=tokens.refresh_token,
        token_type=tokens.token_type,
        user=_user_response(user),
    )


@router.post("/auth/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(
    body: RegisterRequest,
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    email = str(body.email).strip().lower()
    if session.scalar(select(User.id).where(User.email == email)) is not None:
        raise conflict("An account with that email already exists")
    user = User(
        email=email,
        password_hash=hash_password(body.password),
        name=body.name.strip(),
        role="user",
        plan="free",
        status="active",
    )
    session.add(user)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise conflict("An account with that email already exists") from exc
    audit(session, user.id, "auth.register", "user", user.id)
    return _auth_response(session, user, settings)


@router.post("/auth/login", response_model=AuthResponse)
def login(
    body: LoginRequest,
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    user = session.scalar(select(User).where(User.email == str(body.email).strip().lower()))
    if user is None or not verify_password(body.password, user.password_hash):
        raise unauthorized("Invalid email or password")
    if user.status != "active":
        raise unauthorized("Account is suspended")
    audit(session, user.id, "auth.login", "user", user.id)
    return _auth_response(session, user, settings)


@router.post("/auth/refresh", response_model=AuthResponse)
def refresh(
    body: RefreshRequest,
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    tokens, user = rotate_refresh_token(session, body.refresh_token, settings)
    return AuthResponse(
        access_token=tokens.access_token,
        refresh_token=tokens.refresh_token,
        token_type=tokens.token_type,
        user=_user_response(user),
    )


@router.post("/auth/logout")
def logout(body: LogoutRequest, session: Session = Depends(get_db)) -> dict[str, bool]:
    revoke_refresh_token(session, body.refresh_token)
    return {"success": True}


@router.get("/auth/me", response_model=MeResponse)
def me(
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> MeResponse:
    return MeResponse(user=_user_response(user), local_mode=settings.local_mode)


@router.get("/keys", response_model=ApiKeyListResponse)
def list_keys(
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> ApiKeyListResponse:
    rows = session.scalars(
        select(ApiKey).where(ApiKey.user_id == user.id).order_by(ApiKey.created_at.asc())
    ).all()
    return ApiKeyListResponse(
        items=[
            ApiKeyResponse(
                id=row.id,
                provider=row.provider,
                label=row.label,
                base_url=row.base_url,
                model=row.model,
                masked_key=row.key_hint or "••••",
                created_at=row.created_at,
                last_used_at=row.last_used_at,
            )
            for row in rows
        ]
    )


@router.post("/keys", response_model=ApiKeyResponse, status_code=status.HTTP_201_CREATED)
def create_key(
    body: ApiKeyCreateRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiKeyResponse:
    base_url = validate_base_url(body.base_url, provider=body.provider, settings=settings)
    ciphertext, nonce = encrypt_secret(body.api_key, settings.app_encryption_key)
    key = ApiKey(
        user_id=user.id,
        provider=body.provider,
        label=body.label.strip(),
        base_url=base_url,
        model=(body.model or "").strip() or None,
        key_hint=mask_secret(body.api_key),
        encrypted_key=ciphertext,
        key_iv=nonce,
    )
    session.add(key)
    session.flush()
    audit(session, user.id, "api_key.create", "api_key", key.id, {"provider": body.provider})
    session.commit()
    return ApiKeyResponse(
        id=key.id,
        provider=key.provider,
        label=key.label,
        base_url=key.base_url,
        model=key.model,
        masked_key=key.key_hint or "••••",
        created_at=key.created_at,
        last_used_at=key.last_used_at,
    )


@router.delete("/keys/{key_id}")
def delete_key(
    key_id: str,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> dict[str, bool]:
    key = session.get(ApiKey, key_id)
    if key is not None and key.user_id == user.id:
        session.delete(key)
        audit(session, user.id, "api_key.delete", "api_key", key_id)
        session.commit()
    return {"success": True}


# Keep TokenResponse exported for type checkers and future flows.
__all__ = ["router", "TokenResponse"]
