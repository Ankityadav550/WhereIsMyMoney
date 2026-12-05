from __future__ import annotations

from datetime import datetime, timedelta, timezone
import secrets
from typing import Any

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Request, Response, status

from backend import config, database as db, security
from backend.deps import get_current_user
from backend.schemas import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
)

logger = config.get_logger("whereismymoney.auth")
router = APIRouter(prefix="/auth", tags=["Authentication"])

REFRESH_COOKIE_NAME = "wimm_refresh_token"
CSRF_COOKIE_NAME = "wimm_csrf_token"


def _normalize_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _issue_session_cookies_and_tokens(
    response: Response, user: dict[str, Any]
) -> dict[str, Any]:
    access_minutes = config.get_access_token_minutes()
    refresh_days = config.get_refresh_token_days()

    access_token = security.create_access_token(
        user["id"],
        user["email"],
        expires_delta=timedelta(minutes=access_minutes),
    )
    raw_refresh = security.generate_opaque_token()
    csrf_token = security.generate_opaque_token()
    expires_at = datetime.now(timezone.utc) + timedelta(days=refresh_days)

    db.create_refresh_session(
        user_id=user["id"],
        token_hash=security.hash_token(raw_refresh),
        csrf_token=csrf_token,
        expires_at=expires_at,
    )

    secure_cookie = config.is_cookie_secure()
    samesite_cookie = config.get_cookie_samesite()
    max_age = refresh_days * 24 * 60 * 60

    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=raw_refresh,
        httponly=True,
        secure=secure_cookie,
        samesite=samesite_cookie,
        path="/auth",
        max_age=max_age,
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        secure=secure_cookie,
        samesite=samesite_cookie,
        path="/",
        max_age=max_age,
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": access_minutes * 60,
        "csrf_token": csrf_token,
        "user": user,
    }


def _enforce_auth_limit(request: Request, action: str, max_requests: int, window_seconds: int = 60) -> None:
    client_ip = request.client.host if request.client else "unknown"
    try:
        security.enforce_rate_limit(f"{action}:{client_ip}", max_requests=max_requests, window_seconds=window_seconds)
    except security.RateLimitExceeded as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
            headers={"Retry-After": str(exc.retry_after)},
        ) from exc


def _clear_auth_cookies(response: Response) -> None:
    secure_cookie = config.is_cookie_secure()
    samesite_cookie = config.get_cookie_samesite()
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path="/auth",
        secure=secure_cookie,
        samesite=samesite_cookie,
    )
    response.delete_cookie(
        key=CSRF_COOKIE_NAME,
        path="/",
        secure=secure_cookie,
        samesite=samesite_cookie,
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(req: RegisterRequest, request: Request, response: Response) -> dict[str, Any]:
    _enforce_auth_limit(request, "register", max_requests=5, window_seconds=60)
    try:
        email = security.validate_email_format(req.email)
        if req.password != req.confirm_password:
            raise ValueError("Passwords do not match.")
        security.validate_password_strength(req.password)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if db.get_user_by_email(email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    pw_hash = security.hash_password(req.password)
    user = db.create_user(req.full_name, email, pw_hash)
    db.add_action("auth", f"Registered account {email}", user_id=user["id"])
    logger.info("Registered new user id=%s", user["id"])
    return _issue_session_cookies_and_tokens(response, user)


@router.post("/login")
def login(req: LoginRequest, request: Request, response: Response) -> dict[str, Any]:
    _enforce_auth_limit(request, "login", max_requests=10, window_seconds=60)
    email = (req.email or "").strip().lower()
    user_with_hash = db.get_user_by_email(email, include_hash=True)
    if not user_with_hash or not security.verify_password(
        req.password, user_with_hash.get("password_hash", "")
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user_with_hash.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is disabled.",
        )

    user = {k: v for k, v in user_with_hash.items() if k != "password_hash"}
    logger.info("User logged in id=%s", user["id"])
    return _issue_session_cookies_and_tokens(response, user)


@router.post("/refresh")
def refresh_session(
    response: Response,
    wimm_refresh_token: str | None = Cookie(default=None),
    wimm_csrf_token: str | None = Cookie(default=None),
    x_csrf_token: str | None = Header(default=None),
) -> dict[str, Any]:
    if not wimm_refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh session not found.",
        )
    if not x_csrf_token or not wimm_csrf_token or not secrets.compare_digest(
        x_csrf_token, wimm_csrf_token
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF token validation failed.",
        )

    token_hash = security.hash_token(wimm_refresh_token)
    session_row = db.get_refresh_session_by_hash(token_hash)
    if not session_row or session_row["revoked"]:
        _clear_auth_cookies(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh session has been revoked or is invalid.",
        )

    if not secrets.compare_digest(x_csrf_token, session_row["csrf_token"]):
        _clear_auth_cookies(response)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF session mismatch.",
        )

    if _normalize_utc(session_row["expires_at"]) <= datetime.now(timezone.utc):
        db.revoke_refresh_session(session_row["id"])
        _clear_auth_cookies(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh session expired. Please sign in again.",
        )

    user = db.get_user_by_id(session_row["user_id"])
    if not user or not user.get("is_active", True):
        db.revoke_refresh_session(session_row["id"])
        _clear_auth_cookies(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account unavailable.",
        )

    # Rotate refresh token
    db.revoke_refresh_session(session_row["id"])
    return _issue_session_cookies_and_tokens(response, user)


@router.post("/logout")
def logout(
    response: Response,
    wimm_refresh_token: str | None = Cookie(default=None),
    wimm_csrf_token: str | None = Cookie(default=None),
    x_csrf_token: str | None = Header(default=None),
) -> dict[str, str]:
    if wimm_refresh_token:
        if wimm_csrf_token and x_csrf_token and secrets.compare_digest(
            x_csrf_token, wimm_csrf_token
        ):
            db.revoke_refresh_session_by_hash(security.hash_token(wimm_refresh_token))
        elif not wimm_csrf_token:
            db.revoke_refresh_session_by_hash(security.hash_token(wimm_refresh_token))
        else:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="CSRF token validation failed.",
            )
    _clear_auth_cookies(response)
    return {"status": "logged_out"}


@router.get("/me")
def get_profile(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return current_user


@router.post("/change-password")
def change_password(
    req: ChangePasswordRequest,
    response: Response,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_with_hash = db.get_user_by_id(current_user["id"], include_hash=True)
    if not user_with_hash or not security.verify_password(
        req.current_password, user_with_hash.get("password_hash", "")
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    if req.new_password != req.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New passwords do not match.",
        )
    try:
        security.validate_password_strength(req.new_password)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    db.update_user_password(current_user["id"], security.hash_password(req.new_password))
    db.revoke_all_user_sessions(current_user["id"])
    db.add_action("auth", "Changed account password", user_id=current_user["id"])
    tokens = _issue_session_cookies_and_tokens(response, current_user)
    return {"message": "Password updated successfully.", **tokens}


@router.post("/forgot-password")
def forgot_password(req: ForgotPasswordRequest, request: Request) -> dict[str, Any]:
    _enforce_auth_limit(request, "forgot_password", max_requests=5, window_seconds=60)
    try:
        email = security.validate_email_format(req.email)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    user = db.get_user_by_email(email)
    dev_token: str | None = None
    if user and user.get("is_active", True):
        raw_token = security.generate_opaque_token()
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)
        db.create_password_reset_token(
            user_id=user["id"],
            token_hash=security.hash_token(raw_token),
            expires_at=expires_at,
        )
        logger.info("Generated password reset token for user id=%s", user["id"])
        if config.is_development():
            dev_token = raw_token

    payload: dict[str, Any] = {
        "message": (
            "If an account with that email exists, a single-use password reset token has been generated."
        ),
        "email_configured": False,
        "email_sent": False,
        "delivery_notice": (
            "Email delivery (SMTP) is not configured on this server; no email was sent."
        ),
    }
    if dev_token is not None:
        payload["dev_only"] = True
        payload["dev_reset_token"] = dev_token
    return payload


@router.post("/reset-password")
def reset_password(req: ResetPasswordRequest, request: Request) -> dict[str, str]:
    _enforce_auth_limit(request, "reset_password", max_requests=10, window_seconds=60)
    if req.new_password != req.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Passwords do not match.",
        )
    try:
        security.validate_password_strength(req.new_password)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    token_hash = security.hash_token(req.token.strip())
    tok_row = db.get_password_reset_token(token_hash)
    if not tok_row or tok_row["used"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or already used reset token.",
        )
    if _normalize_utc(tok_row["expires_at"]) <= datetime.now(timezone.utc):
        db.mark_password_reset_used(tok_row["id"])
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reset token has expired. Request a new one.",
        )

    db.update_user_password(tok_row["user_id"], security.hash_password(req.new_password))
    db.mark_password_reset_used(tok_row["id"])
    db.revoke_all_user_sessions(tok_row["user_id"])
    db.add_action("auth", "Reset account password", user_id=tok_row["user_id"])
    return {"message": "Password has been reset successfully. You can now sign in."}
