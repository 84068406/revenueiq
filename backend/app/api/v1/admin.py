from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentContext, get_current_context, hash_password, require_role
from app.models.entities import (
    AuditLog,
    DataSourceConfig,
    Notification,
    ReportRecord,
    User,
    UserPreference,
    WorkspaceMember,
)
from app.schemas.api import (
    DataSourceCreate,
    MemberRoleUpdate,
    PreferencesUpdate,
    ReportGenerateRequest,
    UserInviteRequest,
)
from app.services.analytics_service import get_active_dataset
from app.services.audit_service import log_audit, push_notification
from app.services.report_service import generate_report

router = APIRouter(tags=["Reports & Administration"])


# --- Reports ---
@router.get("/reports")
def list_reports(ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    rows = (
        db.query(ReportRecord)
        .filter(ReportRecord.workspace_id == ctx.workspace_id)
        .order_by(ReportRecord.created_at.desc())
        .limit(80)
        .all()
    )
    return [
        {
            "id": r.id,
            "name": r.name,
            "report_type": r.report_type,
            "file_format": r.file_format,
            "file_size_bytes": r.file_size_bytes,
            "filters_applied": r.filters_applied,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/reports/generate", status_code=201)
def create_report(
    payload: ReportGenerateRequest,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ds = get_active_dataset(db, ctx.workspace_id, payload.dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="No active dataset.")
    rec = generate_report(
        db=db,
        workspace_id=ctx.workspace_id,
        dataset=ds,
        user_id=ctx.user_id,
        report_type=payload.report_type,
        file_format=payload.file_format,
        custom_name=payload.name,
        start_date=payload.start_date,
        end_date=payload.end_date,
        region=payload.region,
        category=payload.category,
    )
    log_audit(db, ctx.workspace_id, "report.generated", ctx.user_id, ctx.user.email, "report", rec.id, {"type": rec.report_type, "format": rec.file_format})
    push_notification(db, ctx.workspace_id, f"Report Ready: {rec.name}", f"Generated {rec.file_format.upper()} export ({rec.file_size_bytes:,} bytes).", "success", "report", "/reports")
    db.commit()
    return {
        "id": rec.id,
        "name": rec.name,
        "report_type": rec.report_type,
        "file_format": rec.file_format,
        "file_size_bytes": rec.file_size_bytes,
        "created_at": rec.created_at.isoformat(),
    }


@router.get("/reports/{report_id}/download")
def download_report(
    report_id: str,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    rec = db.query(ReportRecord).filter(ReportRecord.id == report_id, ReportRecord.workspace_id == ctx.workspace_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Report not found.")
    path = Path(rec.file_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Report file missing from storage.")
    mime = {
        "pdf": "application/pdf",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "csv": "text/csv",
    }.get(rec.file_format, "application/octet-stream")
    return FileResponse(path, media_type=mime, filename=path.name)


# --- Notifications ---
@router.get("/notifications")
def list_notifications(ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    rows = (
        db.query(Notification)
        .filter(Notification.workspace_id == ctx.workspace_id)
        .order_by(Notification.created_at.desc())
        .limit(60)
        .all()
    )
    return [
        {
            "id": n.id,
            "title": n.title,
            "message": n.message,
            "severity": n.severity,
            "category": n.category,
            "link": n.link,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat(),
        }
        for n in rows
    ]


@router.patch("/notifications/{notif_id}/read")
def mark_notification_read(notif_id: str, ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    n = db.query(Notification).filter(Notification.id == notif_id, Notification.workspace_id == ctx.workspace_id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found.")
    n.is_read = True
    db.commit()
    return {"id": n.id, "is_read": True}


@router.post("/notifications/read-all")
def mark_all_read(ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    db.query(Notification).filter(Notification.workspace_id == ctx.workspace_id, Notification.is_read.is_(False)).update({"is_read": True})
    db.commit()
    return {"message": "All notifications marked as read."}


# --- Audit Logs ---
@router.get("/audit-logs")
def list_audit_logs(
    search: str = Query("", max_length=120),
    limit: int = Query(100, ge=10, le=300),
    ctx: CurrentContext = Depends(require_role("analyst")),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog).filter(AuditLog.workspace_id == ctx.workspace_id)
    if search:
        like = f"%{search}%"
        q = q.filter((AuditLog.action.ilike(like)) | (AuditLog.user_email.ilike(like)) | (AuditLog.resource_type.ilike(like)))
    rows = q.order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [
        {
            "id": a.id,
            "user_email": a.user_email,
            "action": a.action,
            "resource_type": a.resource_type,
            "resource_id": a.resource_id,
            "details": a.details or {},
            "ip_address": a.ip_address,
            "created_at": a.created_at.isoformat(),
        }
        for a in rows
    ]


# --- User Management (RBAC) ---
@router.get("/users")
def list_workspace_users(
    ctx: CurrentContext = Depends(require_role("manager")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(WorkspaceMember, User)
        .join(User, WorkspaceMember.user_id == User.id)
        .filter(WorkspaceMember.workspace_id == ctx.workspace_id)
        .order_by(WorkspaceMember.joined_at.asc())
        .all()
    )
    return [
        {
            "member_id": m.id,
            "user_id": u.id,
            "email": u.email,
            "full_name": u.full_name,
            "job_title": u.job_title,
            "avatar_initials": u.avatar_initials,
            "role_name": m.role_name,
            "is_active": m.is_active,
            "is_demo": u.is_demo,
            "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
            "joined_at": m.joined_at.isoformat(),
        }
        for m, u in rows
    ]


@router.post("/users", status_code=201)
def invite_workspace_user(
    payload: UserInviteRequest,
    ctx: CurrentContext = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        existing_mem = db.query(WorkspaceMember).filter(WorkspaceMember.workspace_id == ctx.workspace_id, WorkspaceMember.user_id == existing.id).first()
        if existing_mem:
            raise HTTPException(status_code=409, detail="User is already a member of this workspace.")
        user = existing
    else:
        initials = "".join(p[0].upper() for p in payload.full_name.split()[:2]) or "RQ"
        user = User(
            email=payload.email.lower(),
            full_name=payload.full_name.strip(),
            hashed_password=hash_password(payload.password),
            job_title=payload.job_title.strip(),
            avatar_initials=initials,
            is_active=True,
        )
        db.add(user)
        db.flush()

    mem = WorkspaceMember(workspace_id=ctx.workspace_id, user_id=user.id, role_name=payload.role_name, is_active=True)
    db.add(mem)
    db.add(UserPreference(user_id=user.id, workspace_id=ctx.workspace_id, theme="dark", currency=ctx.workspace.base_currency))
    log_audit(db, ctx.workspace_id, "user.invited", ctx.user_id, ctx.user.email, "user", user.id, {"role": payload.role_name, "email": user.email})
    db.commit()
    return {"member_id": mem.id, "user_id": user.id, "email": user.email, "role_name": mem.role_name}


@router.patch("/users/{member_id}")
def update_workspace_member(
    member_id: str,
    payload: MemberRoleUpdate,
    ctx: CurrentContext = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    mem = db.query(WorkspaceMember).filter(WorkspaceMember.id == member_id, WorkspaceMember.workspace_id == ctx.workspace_id).first()
    if not mem:
        raise HTTPException(status_code=404, detail="Member not found.")
    if payload.role_name is not None:
        mem.role_name = payload.role_name
    if payload.is_active is not None:
        if mem.user_id == ctx.user_id and not payload.is_active:
            raise HTTPException(status_code=400, detail="You cannot deactivate your own membership.")
        mem.is_active = payload.is_active
    log_audit(db, ctx.workspace_id, "user.role_updated", ctx.user_id, ctx.user.email, "member", mem.id, {"role": mem.role_name, "is_active": mem.is_active})
    db.commit()
    return {"member_id": mem.id, "role_name": mem.role_name, "is_active": mem.is_active}


# --- Settings / Preferences ---
@router.get("/settings/preferences")
def get_preferences(ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    pref = db.query(UserPreference).filter(UserPreference.user_id == ctx.user_id, UserPreference.workspace_id == ctx.workspace_id).first()
    if not pref:
        pref = UserPreference(user_id=ctx.user_id, workspace_id=ctx.workspace_id, theme="dark", currency=ctx.workspace.base_currency)
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return {
        "theme": pref.theme,
        "currency": pref.currency,
        "reduced_motion": pref.reduced_motion,
        "low_effects": pref.low_effects,
        "sidebar_collapsed": pref.sidebar_collapsed,
        "email_notifications": pref.email_notifications,
        "ui_mode": getattr(pref, "ui_mode", "simple") or "simple",
        "language": getattr(pref, "language", "en") or "en",
        "date_format": getattr(pref, "date_format", "DD/MM/YYYY") or "DD/MM/YYYY",
        "financial_year_mode": getattr(pref, "financial_year_mode", "india_apr_mar") or "india_apr_mar",
        "onboarding_completed": bool(getattr(pref, "onboarding_completed", False)),
    }


@router.patch("/settings/preferences")
def update_preferences(
    payload: PreferencesUpdate,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    pref = db.query(UserPreference).filter(UserPreference.user_id == ctx.user_id, UserPreference.workspace_id == ctx.workspace_id).first()
    if not pref:
        pref = UserPreference(user_id=ctx.user_id, workspace_id=ctx.workspace_id)
        db.add(pref)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(pref, k, v)
    db.commit()
    db.refresh(pref)
    return {
        "theme": pref.theme,
        "currency": pref.currency,
        "reduced_motion": pref.reduced_motion,
        "low_effects": pref.low_effects,
        "sidebar_collapsed": pref.sidebar_collapsed,
        "email_notifications": pref.email_notifications,
        "ui_mode": getattr(pref, "ui_mode", "simple") or "simple",
        "language": getattr(pref, "language", "en") or "en",
        "date_format": getattr(pref, "date_format", "DD/MM/YYYY") or "DD/MM/YYYY",
        "financial_year_mode": getattr(pref, "financial_year_mode", "india_apr_mar") or "india_apr_mar",
        "onboarding_completed": bool(getattr(pref, "onboarding_completed", False)),
    }


# --- Data Sources ---
@router.get("/data-sources")
def list_data_sources(ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    rows = db.query(DataSourceConfig).filter(DataSourceConfig.workspace_id == ctx.workspace_id).order_by(DataSourceConfig.created_at.asc()).all()
    return [
        {
            "id": r.id,
            "name": r.name,
            "connector_type": r.connector_type,
            "status": r.status,
            "last_sync_at": r.last_sync_at.isoformat() if r.last_sync_at else None,
            "config_meta": r.config_meta or {},
        }
        for r in rows
    ]


@router.post("/data-sources", status_code=201)
def create_data_source(
    payload: DataSourceCreate,
    ctx: CurrentContext = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    ds = DataSourceConfig(
        workspace_id=ctx.workspace_id,
        name=payload.name.strip(),
        connector_type=payload.connector_type,
        status="configured",
        config_meta=payload.config_meta,
    )
    db.add(ds)
    db.commit()
    db.refresh(ds)
    return {"id": ds.id, "name": ds.name, "connector_type": ds.connector_type, "status": ds.status}
