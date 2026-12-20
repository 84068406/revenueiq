from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentContext, get_current_context, require_role
from app.models.entities import CleaningRun, Dataset
from app.services.audit_service import log_audit, push_notification
from app.services.cleaning_service import run_smart_clean
from app.services.import_service import (
    detect_column_mapping,
    execute_commit_import,
    load_staged_upload,
    read_dataframe,
    validate_dataset_rows,
)

router = APIRouter(prefix="/cleaning", tags=["Smart Data Cleaning"])


class SmartCleanRequest(BaseModel):
    upload_token: Optional[str] = None
    dataset_id: Optional[str] = None
    sheet_name: Optional[str] = None
    header_row: Optional[int] = Field(default=None, ge=0, le=50)
    date_order: str = Field(default="auto", pattern="^(auto|DMY|MDY)$")


class AutoCleanImportRequest(BaseModel):
    upload_token: str
    dataset_name: str = ""
    currency: str = "INR"
    sheet_name: Optional[str] = None
    header_row: Optional[int] = Field(default=None, ge=0, le=50)
    date_order: str = Field(default="auto", pattern="^(auto|DMY|MDY)$")
    idempotency_key: str = ""


@router.post("/smart-clean")
def smart_clean_endpoint(
    payload: SmartCleanRequest,
    ctx: CurrentContext = Depends(require_role("analyst")),
    db: Session = Depends(get_db),
):
    if payload.upload_token:
        content, filename = load_staged_upload(payload.upload_token)
        ds_id = None
    elif payload.dataset_id:
        ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.workspace_id == ctx.workspace_id).first()
        if not ds or not ds.source_file_path or not Path(ds.source_file_path).exists():
            raise HTTPException(status_code=404, detail="Original uploaded file not found for this dataset.")
        content = Path(ds.source_file_path).read_bytes()
        filename = ds.source_filename or Path(ds.source_file_path).name
        ds_id = ds.id
    else:
        raise HTTPException(status_code=400, detail="Provide an uploaded file token or dataset ID.")

    res = run_smart_clean(
        db=db,
        workspace_id=ctx.workspace_id,
        user_id=ctx.user_id,
        content=content,
        filename=filename,
        dataset_id=ds_id,
        sheet_name=payload.sheet_name,
        header_row=payload.header_row,
        date_order=payload.date_order,
    )
    log_audit(db, ctx.workspace_id, "data.smart_cleaned", ctx.user_id, ctx.user.email, "cleaning_run", res["run_id"], {"before": res["quality_score_before"], "after": res["quality_score_after"]})
    push_notification(db, ctx.workspace_id, f"Smart Cleaning Complete: {filename}", f"Quality score improved from {res['quality_score_before']}% to {res['quality_score_after']}%. {res['formatting_fixed']} values standardized.", "success", "cleaning", "/data-quality")
    db.commit()
    return res


@router.post("/auto-clean-import")
def auto_clean_and_import(
    payload: AutoCleanImportRequest,
    ctx: CurrentContext = Depends(require_role("analyst")),
    db: Session = Depends(get_db),
):
    """Single-click: Profile → Smart Clean → Auto Map → Validate → Import → Activate.
    Pauses honestly if no revenue column is detected or dates are ambiguous."""
    content, filename = load_staged_upload(payload.upload_token)
    clean_res = run_smart_clean(
        db=db,
        workspace_id=ctx.workspace_id,
        user_id=ctx.user_id,
        content=content,
        filename=filename,
        sheet_name=payload.sheet_name,
        header_row=payload.header_row,
        date_order=payload.date_order,
    )
    if clean_res.get("ambiguous_dates") and payload.date_order == "auto":
        return {
            "status": "needs_review",
            "reason": "ambiguous_dates",
            "message": "We noticed date values that could be DD/MM/YYYY or MM/DD/YYYY. Please confirm the date format before importing.",
            "cleaning": clean_res,
        }

    # Read cleaned CSV for reliable ingestion while keeping original preserved
    cleaned_bytes = Path(clean_res["cleaned_csv_path"]).read_bytes()
    df, *_ = read_dataframe(cleaned_bytes, "cleaned.csv")
    mapping_rich = detect_column_mapping(list(df.columns))
    mapping = {k: v["column"] for k, v in mapping_rich.items()}
    val = validate_dataset_rows(df, mapping, date_order=payload.date_order)

    if not val["capabilities"]["has_revenue"]:
        return {
            "status": "needs_review",
            "reason": "missing_revenue_column",
            "message": "We couldn't automatically identify your sales or revenue column. Please select it manually in Column Mapping.",
            "cleaning": clean_res,
            "suggested_mapping": mapping,
        }

    import_res = execute_commit_import(
        db=db,
        workspace_id=ctx.workspace_id,
        user_id=ctx.user_id,
        user_email=ctx.user.email,
        content=cleaned_bytes,
        filename=filename,
        dataset_name=payload.dataset_name or Path(filename).stem.replace("_", " ").strip(),
        currency=payload.currency,
        mapping=mapping,
        date_order=payload.date_order,
        allow_partial=True,
        idempotency_key=payload.idempotency_key,
    )
    return {
        "status": import_res["status"],
        "cleaning": clean_res,
        "import": import_res,
    }


@router.get("/runs")
def list_cleaning_runs(ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    rows = (
        db.query(CleaningRun)
        .filter(CleaningRun.workspace_id == ctx.workspace_id)
        .order_by(CleaningRun.created_at.desc())
        .limit(40)
        .all()
    )
    return [
        {
            "id": r.id,
            "dataset_id": r.dataset_id,
            "filename": r.filename,
            "status": r.status,
            "original_rows": r.original_rows,
            "cleaned_rows": r.cleaned_rows,
            "missing_found": r.missing_found,
            "duplicates_flagged": r.duplicates_flagged,
            "outliers_flagged": r.outliers_flagged,
            "formatting_fixed": r.formatting_fixed,
            "quality_score_before": r.quality_score_before,
            "quality_score_after": r.quality_score_after,
            "transformations": r.transformations or [],
            "column_summary": r.column_summary or [],
            "has_cleaned_csv": bool(r.cleaned_csv_path and Path(r.cleaned_csv_path).exists()),
            "has_report_json": bool(r.report_json_path and Path(r.report_json_path).exists()),
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/runs/{run_id}/undo")
def undo_cleaning_run(run_id: str, ctx: CurrentContext = Depends(require_role("analyst")), db: Session = Depends(get_db)):
    run = db.query(CleaningRun).filter(CleaningRun.id == run_id, CleaningRun.workspace_id == ctx.workspace_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Cleaning run not found.")
    run.status = "undone"
    if run.dataset_id:
        ds = db.query(Dataset).filter(Dataset.id == run.dataset_id, Dataset.workspace_id == ctx.workspace_id).first()
        if ds:
            ds.quality_score = run.quality_score_before
    log_audit(db, ctx.workspace_id, "data.cleaning_undone", ctx.user_id, ctx.user.email, "cleaning_run", run.id)
    db.commit()
    return {"id": run.id, "status": "undone", "restored_quality_score": run.quality_score_before}


@router.get("/runs/{run_id}/download-cleaned")
def download_cleaned_csv(run_id: str, ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    run = db.query(CleaningRun).filter(CleaningRun.id == run_id, CleaningRun.workspace_id == ctx.workspace_id).first()
    if not run or not run.cleaned_csv_path or not Path(run.cleaned_csv_path).exists():
        raise HTTPException(status_code=404, detail="Cleaned CSV not found.")
    return FileResponse(run.cleaned_csv_path, media_type="text/csv", filename=f"cleaned_{run.filename}.csv")


@router.get("/runs/{run_id}/download-report")
def download_cleaning_report(run_id: str, ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    run = db.query(CleaningRun).filter(CleaningRun.id == run_id, CleaningRun.workspace_id == ctx.workspace_id).first()
    if not run or not run.report_json_path or not Path(run.report_json_path).exists():
        raise HTTPException(status_code=404, detail="Cleaning report not found.")
    return FileResponse(run.report_json_path, media_type="application/json", filename=f"cleaning_report_{run.id[:8]}.json")
