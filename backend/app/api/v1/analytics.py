from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentContext, get_current_context, require_role
from app.models.entities import Expense
from app.schemas.api import ExpenseCreate
from app.services.analytics_service import (
    get_active_dataset,
    get_business_performance,
    get_executive_overview,
    get_expense_intelligence,
    get_product_intelligence,
    get_profitability_analytics,
    get_regional_intelligence,
    get_revenue_analytics,
    get_sales_analytics,
)
from app.services.audit_service import log_audit
from app.services.customer_service import get_customer_intelligence

router = APIRouter(tags=["Analytics & Intelligence"])


def _no_dataset_payload(module: str):
    return {
        "empty": True,
        "state": "no_dataset",
        "module": module,
        "message": "No active dataset in this workspace yet. Import a CSV, XLSX, or JSON file to begin.",
    }


def _require_dataset(db: Session, workspace_id: str, dataset_id: Optional[str]):
    return get_active_dataset(db, workspace_id, dataset_id)


@router.get("/dashboard/overview")
def dashboard_overview(
    dataset_id: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    region: Optional[str] = None,
    category: Optional[str] = None,
    channel: Optional[str] = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ds = _require_dataset(db, ctx.workspace_id, dataset_id)
    if not ds:
        return _no_dataset_payload("overview")
    res = get_executive_overview(db, ctx.workspace_id, ds, start_date, end_date, region, category, channel)
    if res.get("empty"):
        res["state"] = "no_matching_records"
    return res


@router.get("/dashboard/performance")
def dashboard_performance(
    dataset_id: Optional[str] = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ds = _require_dataset(db, ctx.workspace_id, dataset_id)
    if not ds:
        return _no_dataset_payload("performance")
    return get_business_performance(db, ctx.workspace_id, ds)


@router.get("/revenue/analytics")
def revenue_analytics(
    dataset_id: Optional[str] = None,
    granularity: str = Query("monthly", pattern="^(daily|weekly|monthly|quarterly|yearly)$"),
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    region: Optional[str] = None,
    category: Optional[str] = None,
    channel: Optional[str] = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ds = _require_dataset(db, ctx.workspace_id, dataset_id)
    if not ds:
        return _no_dataset_payload("revenue")
    return get_revenue_analytics(db, ctx.workspace_id, ds, granularity, start_date, end_date, region, category, channel)


@router.get("/profitability/analytics")
def profitability_analytics(
    dataset_id: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    region: Optional[str] = None,
    category: Optional[str] = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ds = _require_dataset(db, ctx.workspace_id, dataset_id)
    if not ds:
        return _no_dataset_payload("profitability")
    return get_profitability_analytics(db, ctx.workspace_id, ds, start_date, end_date, region, category)


@router.get("/expenses/analytics")
def expenses_analytics(
    dataset_id: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ds = _require_dataset(db, ctx.workspace_id, dataset_id)
    if not ds:
        return _no_dataset_payload("expenses")
    return get_expense_intelligence(db, ctx.workspace_id, ds, start_date, end_date)


@router.post("/expenses", status_code=201)
def create_expense(
    payload: ExpenseCreate,
    dataset_id: Optional[str] = None,
    ctx: CurrentContext = Depends(require_role("manager")),
    db: Session = Depends(get_db),
):
    ds = _require_dataset(db, ctx.workspace_id, dataset_id)
    if not ds:
        raise HTTPException(status_code=400, detail="Import a dataset before logging expenses.")
    exp = Expense(
        workspace_id=ctx.workspace_id,
        dataset_id=ds.id,
        expense_date=payload.expense_date,
        category=payload.category,
        department=payload.department,
        vendor=payload.vendor,
        amount=payload.amount,
        budget_amount=payload.budget_amount,
        description=payload.description,
        is_fixed=payload.is_fixed,
    )
    ds.has_expense_data = True
    db.add(exp)
    log_audit(db, ctx.workspace_id, "expense.created", ctx.user_id, ctx.user.email, "expense", exp.category, {"amount": payload.amount})
    db.commit()
    db.refresh(exp)
    return {"id": exp.id, "category": exp.category, "amount": exp.amount}


@router.get("/sales/analytics")
def sales_analytics(
    dataset_id: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    region: Optional[str] = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ds = _require_dataset(db, ctx.workspace_id, dataset_id)
    if not ds:
        return _no_dataset_payload("sales")
    return get_sales_analytics(db, ctx.workspace_id, ds, start_date, end_date, region)


@router.get("/customers/intelligence")
def customers_intelligence(
    dataset_id: Optional[str] = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ds = _require_dataset(db, ctx.workspace_id, dataset_id)
    if not ds:
        return _no_dataset_payload("customers")
    if ds.has_customer_data is False or ds.has_date_data is False:
        return {
            "empty": True,
            "state": "unsupported_module",
            "module": "customers",
            "message": "Customer RFM & cohort segmentation requires both a Customer ID/Name column and a Transaction Date column.",
        }
    return get_customer_intelligence(db, ctx.workspace_id, ds)


@router.get("/products/intelligence")
def products_intelligence(
    dataset_id: Optional[str] = None,
    category: Optional[str] = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ds = _require_dataset(db, ctx.workspace_id, dataset_id)
    if not ds:
        return _no_dataset_payload("products")
    return get_product_intelligence(db, ctx.workspace_id, ds, category)


@router.get("/regions/intelligence")
def regions_intelligence(
    dataset_id: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ds = _require_dataset(db, ctx.workspace_id, dataset_id)
    if not ds:
        return _no_dataset_payload("regions")
    return get_regional_intelligence(db, ctx.workspace_id, ds, start_date, end_date)
