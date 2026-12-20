from __future__ import annotations

import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    CurrentContext,
    create_access_token,
    generate_secure_token,
    get_current_context,
    hash_password,
    hash_token,
    validate_password_policy,
    verify_password,
)
from app.models.entities import (
    AuthToken,
    EmailOutbox,
    User,
    UserPreference,
    Workspace,
    WorkspaceMember,
)
from app.schemas.api import MessageResponse, UserSummary
from app.services.audit_service import log_audit
from app.services.email_service import send_branded_email

settings = get_settings()
router = APIRouter(prefix="/auth", tags=["Authentication"])

_rate_buckets: dict[str, deque] = defaultdict(deque)
_cooldowns: dict[str, float] = {}


def _check_rate_limit(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    now = time.time()
    q = _rate_buckets[ip]
    while q and now - q[0] > settings.AUTH_RATE_WINDOW_SECONDS:
        q.popleft()
    if len(q) >= settings.AUTH_RATE_LIMIT:
        raise HTTPException(status_code=429, detail="Too many requests. Please wait a minute and try again.")
    q.append(now)


def _set_auth_cookie(response: Response, token: str, max_age_seconds: int) -> None:
    response.set_cookie(
        key=settings.COOKIE_NAME,
        value=token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=max_age_seconds,
        path="/",
    )


def _enforce_policy(password: str) -> None:
    errs = validate_password_policy(password)
    if errs:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=" ".join(errs))


def _build_user_summary(db: Session, user: User, ws: Workspace, role: str) -> dict:
    pref = db.query(UserPreference).filter(UserPreference.user_id == user.id, UserPreference.workspace_id == ws.id).first()
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "job_title": user.job_title,
        "avatar_initials": user.avatar_initials,
        "is_demo": user.is_demo,
        "email_verified": bool(user.email_verified),
        "role": role,
        "workspace_id": ws.id,
        "workspace_name": ws.name,
        "currency": pref.currency if pref else ws.base_currency,
        "ui_mode": pref.ui_mode if pref and pref.ui_mode else "simple",
        "language": pref.language if pref and pref.language else "en",
        "date_format": pref.date_format if pref and pref.date_format else "DD/MM/YYYY",
        "financial_year_mode": pref.financial_year_mode if pref and pref.financial_year_mode else "india_apr_mar",
        "onboarding_completed": bool(pref.onboarding_completed) if pref else False,
    }


def _issue_token(db: Session, user_id: str, purpose: str, expire_minutes: int) -> str:
    raw = generate_secure_token()
    db.add(
        AuthToken(
            user_id=user_id,
            purpose=purpose,
            token_hash=hash_token(raw),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=expire_minutes),
        )
    )
    db.commit()
    return raw


class LoginPayload(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    remember_me: bool = False


class RegisterPayload(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    full_name: str = Field(min_length=2, max_length=160)
    workspace_name: str = Field(default="My Business Workspace", min_length=2, max_length=160)
    industry: str = Field(default="Retail & Business", max_length=100)


class ForgotPasswordPayload(BaseModel):
    email: EmailStr


class ResetPasswordPayload(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    new_password: str = Field(min_length=12, max_length=128)


class VerifyEmailPayload(BaseModel):
    token: str = Field(min_length=10, max_length=200)


class ChangePasswordPayload(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class CreateWorkspacePayload(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    industry: str = Field(default="Retail & Business", max_length=100)
    base_currency: str = Field(default="INR", max_length=8)


class DeleteAccountPayload(BaseModel):
    password: str = Field(min_length=1, max_length=128)
    confirm_text: str


@router.post("/login")
def login(payload: LoginPayload, request: Request, response: Response, db: Session = Depends(get_db)):
    _check_rate_limit(request)
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This account has been deactivated.")

    # Smooth opportunistic upgrade from legacy bcrypt to Argon2id on successful login
    if user.hashed_password.startswith("$2"):
        user.hashed_password = hash_password(payload.password)

    membership = (
        db.query(WorkspaceMember)
        .filter(WorkspaceMember.user_id == user.id, WorkspaceMember.is_active.is_(True))
        .order_by(WorkspaceMember.joined_at.asc())
        .first()
    )
    if not membership:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No active workspace found for this account.")
    ws = db.query(Workspace).filter(Workspace.id == membership.workspace_id).first()
    user.last_login_at = datetime.now(timezone.utc)

    delta = timedelta(days=30) if payload.remember_me else timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    token = create_access_token(user.id, ws.id, membership.role_name, token_version=int(user.token_version or 1), expires_delta=delta)
    _set_auth_cookie(response, token, int(delta.total_seconds()))
    log_audit(db, ws.id, "auth.login", user.id, user.email, "user", user.id, {"remember_me": payload.remember_me}, ip_address=request.client.host if request.client else "")
    db.commit()
    return {"access_token": token, "token_type": "bearer", "user": _build_user_summary(db, user, ws, membership.role_name)}


@router.post("/demo")
def login_demo(request: Request, response: Response, db: Session = Depends(get_db)):
    _check_rate_limit(request)
    user = db.query(User).filter(User.email == settings.DEMO_ADMIN_EMAIL).first()
    if not user:
        raise HTTPException(status_code=404, detail="Demo account is not initialized.")
    membership = db.query(WorkspaceMember).filter(WorkspaceMember.user_id == user.id).first()
    ws = db.query(Workspace).filter(Workspace.id == membership.workspace_id).first()
    user.last_login_at = datetime.now(timezone.utc)
    delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    token = create_access_token(user.id, ws.id, membership.role_name, token_version=int(user.token_version or 1), expires_delta=delta)
    _set_auth_cookie(response, token, int(delta.total_seconds()))
    log_audit(db, ws.id, "auth.demo_login", user.id, user.email, "workspace", ws.id)
    db.commit()
    return {"access_token": token, "token_type": "bearer", "user": _build_user_summary(db, user, ws, membership.role_name)}


@router.post("/register", status_code=201)
def register(payload: RegisterPayload, request: Request, response: Response, db: Session = Depends(get_db)):
    _check_rate_limit(request)
    _enforce_policy(payload.password)
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists. Try signing in instead.")

    initials = "".join(part[0].upper() for part in payload.full_name.split()[:2]) or "RQ"
    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        job_title="Workspace Owner",
        avatar_initials=initials,
        is_active=True,
        is_demo=False,
        email_verified=False,
        token_version=1,
    )
    db.add(user)
    db.flush()

    slug_base = "".join(ch if ch.isalnum() else "-" for ch in payload.workspace_name.lower()).strip("-")[:60] or "workspace"
    ws = Workspace(
        name=payload.workspace_name.strip(),
        slug=f"{slug_base}-{user.id[:6]}",
        industry=payload.industry.strip(),
        base_currency="INR",
        is_demo=False,
    )
    db.add(ws)
    db.flush()

    db.add(WorkspaceMember(workspace_id=ws.id, user_id=user.id, role_name="admin", is_active=True))
    db.add(UserPreference(user_id=user.id, workspace_id=ws.id, theme="dark", currency="INR", ui_mode="simple", language="en"))
    db.commit()

    # Issue single-use email verification token
    raw_verify = _issue_token(db, user.id, "email_verification", settings.VERIFY_TOKEN_EXPIRE_MINUTES)
    verify_url = f"{settings.FRONTEND_URL.rstrip('/')}/verify-email?token={raw_verify}"
    email_res = send_branded_email(
        db,
        to_email=user.email,
        subject="Verify your RevenueIQ account",
        template_type="verify_email",
        title=f"Welcome to RevenueIQ, {user.full_name}",
        intro="Your workspace is ready. Please verify your email address to secure your account and unlock recovery alerts.",
        cta_label="Verify Email Address",
        cta_url=verify_url,
    )

    delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    token = create_access_token(user.id, ws.id, "admin", token_version=1, expires_delta=delta)
    _set_auth_cookie(response, token, int(delta.total_seconds()))
    log_audit(db, ws.id, "auth.register", user.id, user.email, "workspace", ws.id)
    db.commit()
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _build_user_summary(db, user, ws, "admin"),
        "email_delivery": email_res,
    }


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordPayload, request: Request, db: Session = Depends(get_db)):
    _check_rate_limit(request)
    email_l = payload.email.lower()
    now_ts = time.time()
    # 60-second resend cooldown
    if now_ts - _cooldowns.get(f"fp:{email_l}", 0) < 60:
        raise HTTPException(status_code=429, detail="Please wait 60 seconds before requesting another reset link.")
    _cooldowns[f"fp:{email_l}"] = now_ts

    # Anti-enumeration: always return the same generic message regardless of whether account exists
    user = db.query(User).filter(User.email == email_l, User.is_active.is_(True)).first()
    email_info = {"configured": bool(settings.EMAIL_PROVIDER), "delivery_status": "skipped"}
    if user and not user.is_demo:
        # Invalidate previous unused reset tokens for this user
        db.query(AuthToken).filter(
            AuthToken.user_id == user.id,
            AuthToken.purpose == "password_reset",
            AuthToken.used_at.is_(None),
        ).update({"used_at": datetime.now(timezone.utc)})
        db.commit()

        raw_tok = _issue_token(db, user.id, "password_reset", settings.RESET_TOKEN_EXPIRE_MINUTES)
        reset_url = f"{settings.FRONTEND_URL.rstrip('/')}/reset-password?token={raw_tok}"
        email_info = send_branded_email(
            db,
            to_email=user.email,
            subject="Reset your RevenueIQ password",
            template_type="password_reset",
            title="Password Reset Request",
            intro=f"We received a request to reset your RevenueIQ password. This single-use link expires in {settings.RESET_TOKEN_EXPIRE_MINUTES} minutes.",
            cta_label="Reset Password",
            cta_url=reset_url,
            footer_note="If you did not request a password reset, no changes were made to your account.",
        )

    msg = "If an account exists for that email address, a password reset link has been prepared."
    if not email_info.get("configured") and settings.APP_ENV != "production":
        msg += " (Email provider is not configured in development; inspect the server log or /auth/dev-outbox.)"
    return {"message": msg, "email_configured": bool(settings.EMAIL_PROVIDER)}


@router.post("/reset-password")
def reset_password(payload: ResetPasswordPayload, request: Request, db: Session = Depends(get_db)):
    _check_rate_limit(request)
    _enforce_policy(payload.new_password)
    t_hash = hash_token(payload.token)
    tok = (
        db.query(AuthToken)
        .filter(AuthToken.token_hash == t_hash, AuthToken.purpose == "password_reset")
        .first()
    )
    if not tok:
        raise HTTPException(status_code=400, detail="This password reset link is invalid.")
    if tok.used_at is not None:
        raise HTTPException(status_code=400, detail="This reset link has already been used. Please request a new one.")
    exp = tok.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) > exp:
        raise HTTPException(status_code=400, detail="This reset link has expired. Please request a new one.")

    user = db.query(User).filter(User.id == tok.user_id, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(status_code=404, detail="Account not found.")

    user.hashed_password = hash_password(payload.new_password)
    user.token_version = int(user.token_version or 1) + 1  # revoke ALL existing sessions immediately!
    tok.used_at = datetime.now(timezone.utc)
    db.commit()

    send_branded_email(
        db,
        to_email=user.email,
        subject="Your RevenueIQ password was changed",
        template_type="password_changed",
        title="Password Updated Successfully",
        intro="Your RevenueIQ password was just changed and all prior sessions were signed out for your protection.",
    )
    return {"message": "Your password has been updated. Please sign in with your new password."}


@router.post("/verify-email")
def verify_email(payload: VerifyEmailPayload, db: Session = Depends(get_db)):
    t_hash = hash_token(payload.token)
    tok = (
        db.query(AuthToken)
        .filter(AuthToken.token_hash == t_hash, AuthToken.purpose == "email_verification")
        .first()
    )
    if not tok or tok.used_at is not None:
        raise HTTPException(status_code=400, detail="Verification link is invalid or already used.")
    exp = tok.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) > exp:
        raise HTTPException(status_code=400, detail="Verification link has expired. Request a new one from Settings.")
    user = db.query(User).filter(User.id == tok.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Account not found.")
    user.email_verified = True
    tok.used_at = datetime.now(timezone.utc)
    db.commit()
    return {"message": "Email address verified successfully."}


@router.post("/resend-verification")
def resend_verification(ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    if ctx.user.email_verified:
        return {"message": "Your email is already verified."}
    key = f"ve:{ctx.user.email}"
    if time.time() - _cooldowns.get(key, 0) < 60:
        raise HTTPException(status_code=429, detail="Please wait 60 seconds before resending verification.")
    _cooldowns[key] = time.time()
    raw_verify = _issue_token(db, ctx.user.id, "email_verification", settings.VERIFY_TOKEN_EXPIRE_MINUTES)
    verify_url = f"{settings.FRONTEND_URL.rstrip('/')}/verify-email?token={raw_verify}"
    res = send_branded_email(
        db,
        to_email=ctx.user.email,
        subject="Verify your RevenueIQ account",
        template_type="verify_email",
        title="Verify Your Email Address",
        intro="Click below to confirm your email address for RevenueIQ.",
        cta_label="Verify Email",
        cta_url=verify_url,
    )
    return {
        "message": "Verification email sent." if res["delivered"] else "Email provider is not configured in development; link recorded in server outbox.",
        "email_delivery": res,
    }


@router.post("/logout", response_model=MessageResponse)
def logout(response: Response):
    response.delete_cookie(key=settings.COOKIE_NAME, path="/")
    return MessageResponse(message="Signed out successfully.")


@router.post("/logout-all-devices", response_model=MessageResponse)
def logout_all_devices(response: Response, ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    ctx.user.token_version = int(ctx.user.token_version or 1) + 1
    response.delete_cookie(key=settings.COOKIE_NAME, path="/")
    log_audit(db, ctx.workspace_id, "auth.logout_all", ctx.user_id, ctx.user.email, "user", ctx.user_id)
    db.commit()
    return MessageResponse(message="Signed out from all devices.")


@router.get("/me")
def me(ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    return _build_user_summary(db, ctx.user, ctx.workspace, ctx.role)


@router.post("/change-password", response_model=MessageResponse)
def change_password(
    payload: ChangePasswordPayload,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    if ctx.user.is_demo:
        raise HTTPException(status_code=400, detail="Demo account password cannot be changed.")
    if not verify_password(payload.current_password, ctx.user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    _enforce_policy(payload.new_password)
    ctx.user.hashed_password = hash_password(payload.new_password)
    ctx.user.token_version = int(ctx.user.token_version or 1) + 1
    log_audit(db, ctx.workspace_id, "auth.password_changed", ctx.user_id, ctx.user.email, "user", ctx.user_id)
    db.commit()
    return MessageResponse(message="Password updated successfully. Please sign in again on other devices.")


@router.get("/workspaces")
def list_user_workspaces(ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    rows = (
        db.query(WorkspaceMember, Workspace)
        .join(Workspace, WorkspaceMember.workspace_id == Workspace.id)
        .filter(WorkspaceMember.user_id == ctx.user_id, WorkspaceMember.is_active.is_(True))
        .order_by(Workspace.created_at.asc())
        .all()
    )
    return [
        {
            "id": w.id,
            "name": w.name,
            "industry": w.industry,
            "base_currency": w.base_currency,
            "role": m.role_name,
            "is_current": w.id == ctx.workspace_id,
            "is_demo": w.is_demo,
        }
        for m, w in rows
    ]


@router.post("/workspaces", status_code=201)
def create_workspace(
    payload: CreateWorkspacePayload,
    response: Response,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    slug_base = "".join(ch if ch.isalnum() else "-" for ch in payload.name.lower()).strip("-")[:50] or "workspace"
    ws = Workspace(
        name=payload.name.strip(),
        slug=f"{slug_base}-{ctx.user_id[:5]}-{int(time.time()) % 10000}",
        industry=payload.industry.strip(),
        base_currency=payload.base_currency.upper(),
        is_demo=False,
    )
    db.add(ws)
    db.flush()
    db.add(WorkspaceMember(workspace_id=ws.id, user_id=ctx.user_id, role_name="admin", is_active=True))
    db.add(UserPreference(user_id=ctx.user_id, workspace_id=ws.id, theme="dark", currency=ws.base_currency, ui_mode="simple"))
    token = create_access_token(ctx.user_id, ws.id, "admin", token_version=int(ctx.user.token_version or 1))
    _set_auth_cookie(response, token, settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60)
    db.commit()
    return {"access_token": token, "workspace_id": ws.id, "name": ws.name, "user": _build_user_summary(db, ctx.user, ws, "admin")}


@router.post("/workspaces/{workspace_id}/switch")
def switch_workspace(
    workspace_id: str,
    response: Response,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    mem = (
        db.query(WorkspaceMember)
        .filter(WorkspaceMember.user_id == ctx.user_id, WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.is_active.is_(True))
        .first()
    )
    if not mem:
        raise HTTPException(status_code=403, detail="You do not belong to that workspace.")
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    token = create_access_token(ctx.user_id, ws.id, mem.role_name, token_version=int(ctx.user.token_version or 1))
    _set_auth_cookie(response, token, settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60)
    return {"access_token": token, "user": _build_user_summary(db, ctx.user, ws, mem.role_name)}


@router.delete("/account", response_model=MessageResponse)
def delete_account(
    payload: DeleteAccountPayload,
    response: Response,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    if ctx.user.is_demo:
        raise HTTPException(status_code=400, detail="Demo account cannot be deleted.")
    if payload.confirm_text.strip().upper() != "DELETE":
        raise HTTPException(status_code=400, detail="Please type DELETE to confirm permanent account removal.")
    if not verify_password(payload.password, ctx.user.hashed_password):
        raise HTTPException(status_code=401, detail="Incorrect password.")
    db.delete(ctx.user)
    response.delete_cookie(key=settings.COOKIE_NAME, path="/")
    db.commit()
    return MessageResponse(message="Account deleted permanently.")


@router.get("/dev-outbox")
def dev_email_outbox(db: Session = Depends(get_db)):
    """Only active outside production so developers/QA can inspect reset/verify emails without SMTP."""
    if settings.APP_ENV == "production":
        raise HTTPException(status_code=404, detail="Not available in production.")
    rows = db.query(EmailOutbox).order_by(EmailOutbox.created_at.desc()).limit(25).all()
    return [
        {
            "id": r.id,
            "to_email": r.to_email,
            "subject": r.subject,
            "template_type": r.template_type,
            "delivery_status": r.delivery_status,
            "provider": r.provider,
            "action_url": r.action_url,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
