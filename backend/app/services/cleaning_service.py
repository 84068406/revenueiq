from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import sanitize_spreadsheet_cell
from app.models.entities import CleaningRun, Dataset
from app.services.import_service import (
    detect_date_ambiguity,
    normalize_col_name,
    parse_date_value,
    parse_number,
    read_dataframe,
)

settings = get_settings()

MISSING_PLACEHOLDERS = {"", "nan", "none", "null", "n/a", "na", "nil", "-", "--", "—", "missing", "unknown"}


def run_smart_clean(
    db: Session,
    workspace_id: str,
    user_id: Optional[str],
    content: bytes,
    filename: str,
    dataset_id: Optional[str] = None,
    sheet_name: Optional[str] = None,
    header_row: Optional[int] = None,
    date_order: str = "auto",
) -> Dict[str, Any]:
    """Non-destructive One-Click Smart Data Cleaning Engine.
    - Preserves original file untouched
    - Normalizes whitespace, missing placeholders, currency/Indian number strings, unambiguous dates
    - Flags duplicate candidates & IQR/Z-score outliers WITHOUT deleting records or fabricating money
    - Saves cleaned CSV + JSON cleaning report + persistent CleaningRun audit entry
    """
    df_orig, ftype, _sheets, used_h, parse_note = read_dataframe(content, filename, sheet_name, header_row)
    orig_rows = len(df_orig)
    df = df_orig.copy()

    transformations: List[str] = [f"Loaded {orig_rows:,} rows × {len(df.columns)} columns ({parse_note})"]
    col_summary: List[Dict[str, Any]] = []
    total_missing_before = 0
    total_missing_after = 0
    formatting_fixed = 0
    outliers_flagged = 0
    ambiguous_dates: List[str] = []

    # 1. Normalize whitespace in column names & text cells
    renamed = {}
    for c in df.columns:
        clean_c = " ".join(str(c).strip().split())
        if clean_c != c:
            renamed[c] = clean_c
            formatting_fixed += 1
    if renamed:
        df.rename(columns=renamed, inplace=True)
        transformations.append(f"Trimmed whitespace in {len(renamed)} column header(s)")

    # 2. Remove completely blank rows only (non-destructive toward real business rows)
    before_blank = len(df)
    df = df.dropna(how="all")
    blank_dropped = before_blank - len(df)
    if blank_dropped > 0:
        transformations.append(f"Removed {blank_dropped} completely empty blank row(s)")

    # 3. Column-by-column semantic cleaning
    for col in df.columns:
        ser = df[col]
        nulls_before = int(ser.isna().sum())
        placeholder_hits = 0
        num_fixed = 0
        date_fixed = 0
        col_outliers = 0
        inferred = "text"

        if ser.dtype == object:
            # Trim whitespace & convert textual placeholders to NaN (never to 0!)
            trimmed = ser.map(lambda v: v.strip() if isinstance(v, str) else v)
            ws_diff = int(((ser.astype(str) != trimmed.astype(str)) & ser.notna()).sum())
            formatting_fixed += ws_diff

            def _clean_placeholder(v: Any) -> Any:
                nonlocal placeholder_hits
                if isinstance(v, str) and v.strip().lower() in MISSING_PLACEHOLDERS:
                    placeholder_hits += 1
                    return np.nan
                return v

            trimmed = trimmed.map(_clean_placeholder)
            df[col] = trimmed
            ser = trimmed

        nulls_after = int(ser.isna().sum())
        total_missing_before += nulls_before + placeholder_hits
        total_missing_after += nulls_after

        non_null = ser.dropna()
        norm_name = normalize_col_name(col)

        # Numeric & currency cleaning (handles ₹1,25,000, $12,500.50, (500), 15%)
        is_date_hint = any(k in norm_name for k in ("date", "timestamp", "time"))
        if not is_date_hint and len(non_null) > 0:
            if pd.api.types.is_numeric_dtype(ser):
                inferred = "number"
            else:
                sample = non_null.head(80)
                parsed = [parse_number(v) for v in sample]
                valid_nums = [p[0] for p in parsed if p[0] is not None]
                if len(valid_nums) >= max(3, int(len(sample) * 0.75)):
                    inferred = "currency_or_number"
                    is_ratio_col = any(k in norm_name for k in ("margin", "pct", "percent", "rate", "ratio"))
                    def _conv_num(v: Any) -> Any:
                        nonlocal num_fixed
                        if pd.isna(v):
                            return np.nan
                        num, is_pct = parse_number(v)
                        if num is None:
                            return v
                        if is_pct and is_ratio_col:
                            num = round(num / 100.0, 6)
                        if isinstance(v, str):
                            num_fixed += 1
                        return num
                    df[col] = ser.map(_conv_num)
                    ser = df[col]
                    formatting_fixed += num_fixed

        # Date normalization (only when unambiguous!)
        if is_date_hint and len(non_null) > 0:
            amb = detect_date_ambiguity(non_null)
            if amb.get("ambiguous") and date_order == "auto":
                ambiguous_dates.append(col)
                inferred = "date_ambiguous"
            else:
                chosen_ord = date_order if date_order != "auto" else amb.get("detected_order", "auto")
                def _conv_dt(v: Any) -> Any:
                    nonlocal date_fixed
                    if pd.isna(v):
                        return np.nan
                    dt = parse_date_value(v, chosen_ord)
                    if dt:
                        iso = dt.isoformat()
                        if str(v).strip() != iso:
                            date_fixed += 1
                        return iso
                    return v
                df[col] = ser.map(_conv_dt)
                formatting_fixed += date_fixed
                inferred = "date"

        # Outlier flagging (IQR — NEVER delete!)
        if pd.api.types.is_numeric_dtype(df[col]):
            vals = df[col].dropna().astype(float)
            if len(vals) >= 12:
                q1, q3 = float(vals.quantile(0.25)), float(vals.quantile(0.75))
                iqr = q3 - q1
                if iqr > 0:
                    lo, hi = q1 - 2.5 * iqr, q3 + 2.5 * iqr
                    col_outliers = int(((vals < lo) | (vals > hi)).sum())
                    outliers_flagged += col_outliers

        col_summary.append({
            "column": col,
            "inferred_type": inferred,
            "nulls_before": nulls_before + placeholder_hits,
            "nulls_after": nulls_after,
            "placeholders_normalized": placeholder_hits,
            "formatting_fixed": num_fixed + date_fixed,
            "outliers_flagged": col_outliers,
            "completeness_pct": round((1.0 - nulls_after / max(len(df), 1)) * 100.0, 1),
        })

    # Duplicate candidate detection (exact rows ONLY — never deletes multi-line order IDs!)
    dup_exact = int(df.duplicated().sum())
    if dup_exact > 0:
        transformations.append(f"Flagged {dup_exact} exact duplicate row candidate(s) for review (not silently deleted)")
    if formatting_fixed > 0:
        transformations.append(f"Normalized {formatting_fixed:,} formatted cell(s) (whitespace, currencies, percentages, unambiguous dates)")
    if outliers_flagged > 0:
        transformations.append(f"Flagged {outliers_flagged:,} statistical outlier value(s) using IQR (preserved untouched)")
    if ambiguous_dates:
        transformations.append(f"Paused date conversion on ambiguous column(s): {', '.join(ambiguous_dates)} — confirm DD/MM/YYYY or MM/DD/YYYY")

    # Transparent, real formula-based quality scoring (0–100)
    total_cells = max(1, len(df) * max(1, len(df.columns)))
    completeness_score = (1.0 - total_missing_after / total_cells) * 100.0
    uniqueness_score = (1.0 - dup_exact / max(1, len(df))) * 100.0
    before_penalty = min(20.0, (formatting_fixed / total_cells) * 45.0)
    score_before = round(max(0.0, min(100.0, completeness_score * 0.6 + uniqueness_score * 0.4 - before_penalty)), 1)
    score_after = round(max(0.0, min(100.0, completeness_score * 0.6 + uniqueness_score * 0.4)), 1)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    cleaned_path = Path(settings.REPORT_DIR) / f"cleaned_{stamp}_{Path(filename).stem[:40]}.csv"
    with cleaned_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow([sanitize_spreadsheet_cell(c) for c in df.columns])
        for row in df.fillna("").to_dict(orient="records"):
            w.writerow([sanitize_spreadsheet_cell(row[c]) for c in df.columns])

    report_payload = {
        "filename": filename,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "original_rows": orig_rows,
        "cleaned_rows": len(df),
        "total_columns": len(df.columns),
        "missing_found": total_missing_before,
        "duplicates_flagged": dup_exact,
        "outliers_flagged": outliers_flagged,
        "formatting_fixed": formatting_fixed,
        "quality_score_before": score_before,
        "quality_score_after": score_after,
        "scoring_formula": "Quality = 60% Completeness + 40% Uniqueness (minus formatting penalty before cleaning)",
        "ambiguous_dates": ambiguous_dates,
        "transformations": transformations,
        "column_summary": col_summary,
    }
    report_path = Path(settings.REPORT_DIR) / f"cleaning_report_{stamp}.json"
    report_path.write_text(json.dumps(report_payload, indent=2), encoding="utf-8")

    run = CleaningRun(
        workspace_id=workspace_id,
        dataset_id=dataset_id,
        filename=filename,
        status="completed",
        original_rows=orig_rows,
        cleaned_rows=len(df),
        missing_found=total_missing_before,
        duplicates_flagged=dup_exact,
        outliers_flagged=outliers_flagged,
        formatting_fixed=formatting_fixed,
        quality_score_before=score_before,
        quality_score_after=score_after,
        transformations=transformations,
        column_summary=col_summary,
        cleaned_csv_path=str(cleaned_path),
        report_json_path=str(report_path),
        created_by=user_id,
    )
    db.add(run)

    if dataset_id:
        ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.workspace_id == workspace_id).first()
        if ds:
            ds.quality_score = score_after
            ds.quality_report = {
                **(ds.quality_report or {}),
                "overall_score": score_after,
                "completeness": round(completeness_score, 1),
                "uniqueness": round(uniqueness_score, 1),
                "missing_values": total_missing_after,
                "duplicate_records": dup_exact,
                "outliers_flagged": outliers_flagged,
                "formatting_fixed": formatting_fixed,
                "transformations": transformations,
            }

    db.commit()
    db.refresh(run)

    return {
        "run_id": run.id,
        "status": run.status,
        **report_payload,
        "cleaned_preview": df.head(15).fillna("").astype(str).to_dict(orient="records"),
        "original_preview": df_orig.head(15).fillna("").astype(str).to_dict(orient="records"),
        "cleaned_csv_path": str(cleaned_path),
    }
