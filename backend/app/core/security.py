from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, List, Optional

import bcrypt
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db

settings = get_settings()
_argon2 = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2)

ROLE_RANK = {
    "viewer": 1,
    "analyst": 2,
    "manager": 3,
    "admin": 4,
}

COMMON_PASSWORDS = {
    "password", "password123", "password123!", "qwerty123456", "admin123456!",
    "welcome12345", "123456789012", "letmein12345", "iloveyou1234", "revenueiq123",
    "revenueiq2026", "changeme123!", "p@ssword1234", "abc123456789", "monkey123456",
    "dragon123456", "master123456", "sunshine1234", "princess1234", "football1234",
}


def validate_password_policy(password: str) -> List[str]:
    """Enforce enterprise password policy consistently on backend."""
    errors: List[str] = []
    if len(password) < 12:
        errors.append("Password must be at least 12 characters long.")
    if len(password) > 128:
        errors.append("Password cannot exceed 128 characters.")
    if not re.search(r"[A-Z]", password):
        errors.append("Include at least one uppercase letter (A–Z).")
    if not re.search(r"[a-z]", password):
        errors.append("Include at least one lowercase letter (a–z).")
    if not re.search(r"\d", password):
        errors.append("Include at least one number (0–9).")
    if not re.search(r"[^A-Za-z0-9]", password):
        errors.append("Include at least one special character (e.g. !@#$%^&*).")
    if password.lower().strip() in COMMON_PASSWORDS or re.sub(r"[\W_]+", "", password.lower()) in {"password", "qwerty", "123456", "admin", "welcome"}:
        errors.append("This password is too common. Please choose a more unique password.")
    return errors


def hash_password(password: str) -> str:
    """Hash passwords using Argon2id."""
    return _argon2.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify Argon2id hashes, with seamless legacy bcrypt fallback so existing users are never locked out."""
    if not plain_password or not hashed_password:
        return False
    if hashed_password.startswith("$argon2"):
        try:
            return _argon2.verify(hashed_password, plain_password)
        except (VerifyMismatchError, InvalidHashError, Exception):
            return False
    if hashed_password.startswith("$2"):
        try:
            return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
        except Exception:
            return False
    return False


def generate_secure_token() -> str:
    """Generate a cryptographically secure URL-safe single-use token."""
    return secrets.token_urlsafe(32)


def hash_token(raw_token: str) -> str:
    """Store only SHA-256 hex digest of reset/verification tokens in database."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_access_token(
    subject: str,
    workspace_id: str,
    role: str,
    token_version: int = 1,
    expires_delta: Optional[timedelta] = None,
) -> str:
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    payload: dict[str, Any] = {
        "sub": subject,
        "wid": workspace_id,
        "role": role,
        "tv": int(token_version),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session has expired. Please sign in again.",
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials.",
        ) from exc


def extract_token(request: Request) -> Optional[str]:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:].strip()
        if token:
            return token
    cookie_token = request.cookies.get(settings.COOKIE_NAME)
    if cookie_token:
        return cookie_token
    return None


def sanitize_spreadsheet_cell(value: Any) -> Any:
    """Prevent CSV / Excel formula injection (OWASP recommendation)."""
    if isinstance(value, str) and value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def sanitize_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._")
    return cleaned[:120] or "upload"


def safe_digest(text: str) -> str:
    return hmac.new(settings.SECRET_KEY.encode("utf-8"), text.encode("utf-8"), hashlib.sha256).hexdigest()


class CurrentContext:
    def __init__(self, user: Any, workspace: Any, role: str):
        self.user = user
        self.workspace = workspace
        self.role = role
        self.workspace_id: str = workspace.id
        self.user_id: str = user.id

    def has_role(self, min_role: str) -> bool:
        return ROLE_RANK.get(self.role, 0) >= ROLE_RANK.get(min_role, 99)


def get_current_context(
    request: Request,
    db: Session = Depends(get_db),
) -> CurrentContext:
    from app.models.entities import User, Workspace, WorkspaceMember

    token = extract_token(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Please sign in to access this workspace.",
        )
    payload = decode_access_token(token)
    user_id = payload.get("sub")
    workspace_id = payload.get("wid")
    token_ver = int(payload.get("tv", 1))
    if not user_id or not workspace_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session token.")

    user = db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account not found or inactive.")

    # Instant session revocation after password reset or logout-all-devices
    current_tv = int(user.token_version or 1)
    if token_ver != current_tv:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session was revoked for security. Please sign in again.",
        )

    member = (
        db.query(WorkspaceMember)
        .filter(
            WorkspaceMember.user_id == user.id,
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.is_active.is_(True),
        )
        .first()
    )
    if not member:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have access to this workspace.")

    workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not workspace:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found.")

    return CurrentContext(user=user, workspace=workspace, role=member.role_name)


def require_role(min_role: str) -> Callable[..., CurrentContext]:
    def _checker(ctx: CurrentContext = Depends(get_current_context)) -> CurrentContext:
        if not ctx.has_role(min_role):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"This action requires '{min_role}' permissions or higher.",
            )
        return ctx

    return _checker
