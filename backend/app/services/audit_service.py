from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.entities import AuditLog, Notification


def log_audit(
    db: Session,
    workspace_id: str,
    action: str,
    user_id: Optional[str] = None,
    user_email: str = "system",
    resource_type: str = "",
    resource_id: str = "",
    details: Optional[dict[str, Any]] = None,
    ip_address: str = "",
) -> AuditLog:
    entry = AuditLog(
        workspace_id=workspace_id,
        user_id=user_id,
        user_email=user_email,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details or {},
        ip_address=ip_address,
    )
    db.add(entry)
    return entry


def push_notification(
    db: Session,
    workspace_id: str,
    title: str,
    message: str,
    severity: str = "info",
    category: str = "system",
    link: str = "",
    user_id: Optional[str] = None,
) -> Notification:
    notif = Notification(
        workspace_id=workspace_id,
        user_id=user_id,
        title=title,
        message=message,
        severity=severity,
        category=category,
        link=link,
    )
    db.add(notif)
    return notif
