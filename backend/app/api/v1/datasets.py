from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import BASE_DIR, get_settings
from app.core.database import get_db
from app.core.security import CurrentContext, get_current_context, require_role
from app.models.entities import Dataset, ImportJob, Workspace
from app.schemas.api import MessageResponse, WorkspaceUpdate
from app.services.audit_service import log_audit
from app.services.import_service import (
    execute_commit_import,
    load_staged_upload,
    profile_staged_dataset,
    read_dataframe,
    save_staged_upload,
    validate_dataset_rows,
)

settings = get_settings()
router = APIRouter(tags=["Workspaces, Datasets & Imports"])


class DatasetRenameRequest(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    description: Optional[str] = Field(default=None, max_length=600)


class ProfileRequest(BaseModel):
    upload_token: str
    sheet_name: Optional[str] = None
    header_row: Optional[int] = Field(default=None, ge=0, le=50)
    saved_mapping: Optional[Dict[str, Optional[str]]] = None


class ValidateRequest(BaseModel):
    upload_token: str
    sheet_name: Optional[str] = None
    header_row: Optional[int] = Field(default=None, ge=0, le=50)
    mapping: Dict[str, Optional[str]] = Field(default_factory=dict)
    date_order: str = Field(default="auto", pattern="^(auto|DMY|MDY)$")


class CommitRequest(BaseModel):
    upload_token: str
    dataset_name: str = Field(default="", max_length=180)
    currency: str = Field(default="USD", max_length=8)
    sheet_name: Optional[str] = None
    header_row: Optional[int] = Field(default=None, ge=0, le=50)
    mapping: Dict[str, Optional[str]] = Field(default_factory=dict)
    date_order: str = Field(default="auto", pattern="^(auto|DMY|MDY)$")
    allow_partial: bool = False
    idempotency_key: str = Field(default="", max_length=120)


def _serialize_dataset(d: Dataset) -> Dict[str, Any]:
    return {
        "id": d.id,
        "name": d.name,
        "description": d.description or "",
        "source_type": d.source_type,
        "source_filename": d.source_filename or "",
        "currency": d.currency,
        "is_demo": d.is_demo,
        "row_count": d.row_count,
        "customer_count": d.customer_count,
        "product_count": d.product_count,
        "date_min": d.date_min.isoformat() if d.date_min else None,
        "date_max": d.date_max.isoformat() if d.date_max else None,
        "has_cost_data": d.has_cost_data,
        "has_expense_data": d.has_expense_data,
        "has_date_data": True if d.has_date_data is None else bool(d.has_date_data),
        "has_customer_data": True if d.has_customer_data is None else bool(d.has_customer_data),
        "has_product_data": True if d.has_product_data is None else bool(d.has_product_data),
        "has_region_data": True if d.has_region_data is None else bool(d.has_region_data),
        "has_payment_data": True if d.has_payment_data is None else bool(d.has_payment_data),
        "has_profit_column": bool(d.has_profit_column),
        "capabilities": d.capabilities_json or {},
        "column_metadata": d.column_metadata or {},
        "saved_mapping": d.saved_mapping or {},
        "warnings": d.warnings_json or [],
        "quality_score": d.quality_score,
        "has_original_file": bool(d.source_file_path and Path(d.source_file_path).exists()),
        "created_at": d.created_at.isoformat(),
    }


@router.get("/workspaces/current")
def get_workspace(ctx: CurrentContext = Depends(get_current_context)):
    ws = ctx.workspace
    return {
        "id": ws.id,
        "name": ws.name,
        "slug": ws.slug,
        "industry": ws.industry,
        "base_currency": ws.base_currency,
        "fiscal_year_start_month": ws.fiscal_year_start_month,
        "is_demo": ws.is_demo,
        "active_dataset_id": ws.active_dataset_id,
        "role": ctx.role,
    }


@router.patch("/workspaces/current")
def update_workspace(
    payload: WorkspaceUpdate,
    ctx: CurrentContext = Depends(require_role("manager")),
    db: Session = Depends(get_db),
):
    ws = db.query(Workspace).filter(Workspace.id == ctx.workspace_id).first()
    if payload.name is not None:
        ws.name = payload.name.strip()
    if payload.industry is not None:
        ws.industry = payload.industry.strip()
    if payload.base_currency is not None:
        ws.base_currency = payload.base_currency.upper()
    if payload.active_dataset_id is not None:
        ds = db.query(Dataset).filter(Dataset.id == payload.active_dataset_id, Dataset.workspace_id == ctx.workspace_id).first()
        if not ds:
            raise HTTPException(status_code=404, detail="Dataset not found in workspace.")
        ws.active_dataset_id = ds.id
    log_audit(db, ctx.workspace_id, "workspace.updated", ctx.user_id, ctx.user.email, "workspace", ws.id)
    db.commit()
    return {"id": ws.id, "name": ws.name, "base_currency": ws.base_currency, "active_dataset_id": ws.active_dataset_id}


@router.get("/datasets")
def list_datasets(
    include_empty: bool = Query(False),
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    q = db.query(Dataset).filter(Dataset.workspace_id == ctx.workspace_id)
    if not include_empty:
        q = q.filter(Dataset.row_count > 0)
    rows = q.order_by(Dataset.created_at.desc()).all()
    return [_serialize_dataset(d) for d in rows]


@router.get("/datasets/{dataset_id}")
def get_dataset_detail(
    dataset_id: str,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.workspace_id == ctx.workspace_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    return _serialize_dataset(ds)


@router.patch("/datasets/{dataset_id}")
def rename_dataset(
    dataset_id: str,
    payload: DatasetRenameRequest,
    ctx: CurrentContext = Depends(require_role("manager")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.workspace_id == ctx.workspace_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    ds.name = payload.name.strip()
    if payload.description is not None:
        ds.description = payload.description.strip()
    log_audit(db, ctx.workspace_id, "dataset.renamed", ctx.user_id, ctx.user.email, "dataset", ds.id, {"name": ds.name})
    db.commit()
    return _serialize_dataset(ds)


@router.get("/datasets/{dataset_id}/download")
def download_dataset_source(
    dataset_id: str,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.workspace_id == ctx.workspace_id).first()
    if not ds or not ds.source_file_path or not Path(ds.source_file_path).exists():
        raise HTTPException(status_code=404, detail="Original source file is not available for this dataset.")
    return FileResponse(ds.source_file_path, filename=ds.source_filename or Path(ds.source_file_path).name)


@router.get("/datasets/{dataset_id}/quality")
def get_dataset_quality(
    dataset_id: str,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.workspace_id == ctx.workspace_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    return {
        "dataset_id": ds.id,
        "name": ds.name,
        "is_demo": ds.is_demo,
        "row_count": ds.row_count,
        "customer_count": ds.customer_count,
        "product_count": ds.product_count,
        "quality_score": ds.quality_score,
        "capabilities": ds.capabilities_json or {},
        "report": ds.quality_report or {},
    }


@router.post("/datasets/{dataset_id}/activate", response_model=MessageResponse)
def activate_dataset(
    dataset_id: str,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.workspace_id == ctx.workspace_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    if ds.row_count <= 0:
        raise HTTPException(status_code=400, detail="Cannot activate an empty dataset.")
    ctx.workspace.active_dataset_id = ds.id
    log_audit(db, ctx.workspace_id, "dataset.activated", ctx.user_id, ctx.user.email, "dataset", ds.id, {"name": ds.name})
    db.commit()
    return MessageResponse(message=f"Switched active dataset to {ds.name}.", data={"dataset_id": ds.id})


@router.delete("/datasets/{dataset_id}", response_model=MessageResponse)
def delete_dataset(
    dataset_id: str,
    ctx: CurrentContext = Depends(require_role("manager")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.workspace_id == ctx.workspace_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    if ds.is_demo and ctx.workspace.is_demo:
        raise HTTPException(status_code=400, detail="Default demo dataset cannot be deleted inside the shared demo workspace.")
    name = ds.name
    db.delete(ds)
    if ctx.workspace.active_dataset_id == dataset_id:
        fallback = db.query(Dataset).filter(Dataset.workspace_id == ctx.workspace_id, Dataset.id != dataset_id, Dataset.row_count > 0).first()
        ctx.workspace.active_dataset_id = fallback.id if fallback else None
    log_audit(db, ctx.workspace_id, "dataset.deleted", ctx.user_id, ctx.user.email, "dataset", dataset_id, {"name": name})
    db.commit()
    return MessageResponse(message=f"Dataset '{name}' deleted.")


@router.get("/imports/sample-csv")
def download_sample_csv():
    sample_path = Path(BASE_DIR).parent / "sample_data" / "revenueiq_sample_dataset.csv"
    if not sample_path.exists():
        raise HTTPException(status_code=404, detail="Sample CSV not generated yet.")
    return FileResponse(sample_path, media_type="text/csv", filename="revenueiq_sample_dataset.csv")


@router.get("/imports/template-csv")
def download_template_csv():
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([
        "Order ID", "Order Date", "Customer ID", "Customer Name", "Region", "Country",
        "Sales Channel", "Category", "Product Name", "Quantity", "Unit Price",
        "Total Revenue", "Discount Amount", "Tax Amount", "Shipping Cost", "Refund Amount",
        "Total Cost", "Operating Profit", "Amount Paid", "Payment Status",
    ])
    w.writerow([
        "INV-2026-0001", "2026-01-15", "CUST-101", "Acme Holdings", "North America", "United States",
        "Direct", "Cloud Platform", "RevenueIQ Core", "2", "1500.00",
        "2850.00", "150.00", "228.00", "35.00", "0.00",
        "900.00", "1950.00", "3078.00", "paid",
    ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="revenueiq_schema_template.csv"'},
    )


@router.get("/imports/history")
def list_import_history(
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    jobs = (
        db.query(ImportJob)
        .filter(ImportJob.workspace_id == ctx.workspace_id)
        .order_by(ImportJob.created_at.desc())
        .limit(60)
        .all()
    )
    return [
        {
            "id": j.id,
            "dataset_id": j.dataset_id,
            "filename": j.filename,
            "file_type": j.file_type,
            "file_size_bytes": j.file_size_bytes,
            "status": j.status,
            "progress": j.progress,
            "total_rows": j.total_rows,
            "imported_rows": j.imported_rows,
            "duplicate_rows": j.duplicate_rows,
            "invalid_rows": j.invalid_rows,
            "column_mapping": j.column_mapping or {},
            "transformations": j.transformations or [],
            "validation_errors": j.validation_errors or [],
            "warnings": j.warnings_json or [],
            "has_rejected_csv": bool(j.rejected_csv_path and Path(j.rejected_csv_path).exists()),
            "created_at": j.created_at.isoformat(),
        }
        for j in jobs
    ]


@router.get("/imports/jobs/{job_id}/rejected-csv")
def download_rejected_csv(
    job_id: str,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    job = db.query(ImportJob).filter(ImportJob.id == job_id, ImportJob.workspace_id == ctx.workspace_id).first()
    if not job or not job.rejected_csv_path or not Path(job.rejected_csv_path).exists():
        raise HTTPException(status_code=404, detail="No rejected records CSV found for this import job.")
    return FileResponse(job.rejected_csv_path, media_type="text/csv", filename=f"rejected_{job.filename}.csv")


def _validate_upload(file: UploadFile, content: bytes) -> None:
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.MAX_UPLOAD_MB} MB limit.")
    ext = Path(file.filename or "").suffix.lower()
    if ext not in (".csv", ".tsv", ".xlsx", ".xls", ".json"):
        raise HTTPException(status_code=400, detail="Unsupported file format. Please upload CSV, TSV, XLSX, XLS, or JSON.")


# Step 1 & 2: Stage file + Profile
@router.post("/imports/stage")
async def stage_and_profile(
    file: UploadFile = File(...),
    ctx: CurrentContext = Depends(require_role("analyst")),
):
    content = await file.read()
    _validate_upload(file, content)
    try:
        token = save_staged_upload(content, file.filename or "upload.csv")
        profile = profile_staged_dataset(content, file.filename or "upload.csv")
        profile["upload_token"] = token
        profile["file_size_bytes"] = len(content)
        return profile
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Unable to read file: {exc}") from exc


# Re-profile when user changes worksheet or header row
@router.post("/imports/profile")
def reprofile_staged(
    payload: ProfileRequest,
    ctx: CurrentContext = Depends(require_role("analyst")),
):
    try:
        content, filename = load_staged_upload(payload.upload_token)
        profile = profile_staged_dataset(
            content,
            filename,
            sheet_name=payload.sheet_name,
            header_row=payload.header_row,
            saved_mapping=payload.saved_mapping,
        )
        profile["upload_token"] = payload.upload_token
        profile["file_size_bytes"] = len(content)
        return profile
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Unable to profile file: {exc}") from exc


# Step 4: Full transparent validation
@router.post("/imports/validate")
def validate_staged(
    payload: ValidateRequest,
    ctx: CurrentContext = Depends(require_role("analyst")),
):
    try:
        content, filename = load_staged_upload(payload.upload_token)
        df, _ftype, _sheets, used_h, parse_note = read_dataframe(
            content, filename, sheet_name=payload.sheet_name, header_row=payload.header_row
        )
        val = validate_dataset_rows(df, payload.mapping, date_order=payload.date_order)
        # Strip heavy internal lists before returning JSON
        return {
            "parse_note": parse_note,
            "header_row": used_h,
            "total_rows": val["total_rows"],
            "valid_rows": val["valid_rows"],
            "invalid_rows": val["invalid_rows"],
            "duplicate_candidates": val["duplicate_candidates"],
            "date_min": val.get("date_min"),
            "date_max": val.get("date_max"),
            "date_span_days": val.get("date_span_days", 0),
            "ambiguous_date": val.get("ambiguous_date", False),
            "critical_errors": val["critical_errors"][:80],
            "warnings": val["warnings"],
            "info": val["info"],
            "rejected_sample": val["rejected_sample"],
            "capabilities": val["capabilities"],
        }
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Validation failed: {exc}") from exc


# Step 6: Transactional Idempotent Commit
@router.post("/imports/commit")
def commit_staged(
    payload: CommitRequest,
    ctx: CurrentContext = Depends(require_role("analyst")),
    db: Session = Depends(get_db),
):
    try:
        content, filename = load_staged_upload(payload.upload_token)
        result = execute_commit_import(
            db=db,
            workspace_id=ctx.workspace_id,
            user_id=ctx.user_id,
            user_email=ctx.user.email,
            content=content,
            filename=filename,
            dataset_name=payload.dataset_name or Path(filename).stem,
            currency=payload.currency,
            mapping=payload.mapping,
            sheet_name=payload.sheet_name,
            header_row=payload.header_row,
            date_order=payload.date_order,
            allow_partial=payload.allow_partial,
            idempotency_key=payload.idempotency_key,
        )
        return result
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Import commit failed: {exc}") from exc


# Backward-compatible endpoints
@router.post("/imports/preview")
async def preview_import_legacy(
    file: UploadFile = File(...),
    ctx: CurrentContext = Depends(require_role("analyst")),
):
    content = await file.read()
    _validate_upload(file, content)
    return profile_staged_dataset(content, file.filename or "upload.csv")


@router.post("/imports/upload")
async def upload_and_import_legacy(
    file: UploadFile = File(...),
    dataset_name: str = Form(""),
    currency: str = Form("USD"),
    mapping_json: str = Form("{}"),
    ctx: CurrentContext = Depends(require_role("analyst")),
    db: Session = Depends(get_db),
):
    content = await file.read()
    _validate_upload(file, content)
    try:
        mapping = json.loads(mapping_json) if mapping_json else {}
    except Exception:
        mapping = {}
    return execute_commit_import(
        db=db,
        workspace_id=ctx.workspace_id,
        user_id=ctx.user_id,
        user_email=ctx.user.email,
        content=content,
        filename=file.filename or "upload.csv",
        dataset_name=dataset_name or (file.filename or "Imported Dataset"),
        currency=currency,
        mapping=mapping,
        allow_partial=True,
    )
