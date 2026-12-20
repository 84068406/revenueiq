from __future__ import annotations

import csv
import io
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import asc, desc, or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentContext, get_current_context, sanitize_spreadsheet_cell
from app.models.entities import Customer, Order, OrderItem
from app.services.analytics_service import get_active_dataset

router = APIRouter(prefix="/transactions", tags=["Transaction Explorer"])


@router.get("")
def list_transactions(
    dataset_id: Optional[str] = None,
    search: str = Query("", max_length=120),
    region: Optional[str] = None,
    channel: Optional[str] = None,
    status: Optional[str] = None,
    payment_status: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    sort_by: str = Query("order_date", pattern="^(order_date|net_revenue|gross_amount|discount_amount|refund_amount|external_order_id)$"),
    sort_dir: str = Query("desc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=5, le=200),
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ds = get_active_dataset(db, ctx.workspace_id, dataset_id)
    if not ds:
        return {"items": [], "total": 0, "page": page, "page_size": page_size, "total_pages": 0}

    q = (
        db.query(Order, Customer.name.label("customer_name"))
        .outerjoin(Customer, Order.customer_id == Customer.id)
        .filter(Order.workspace_id == ctx.workspace_id, Order.dataset_id == ds.id)
    )
    if search:
        like = f"%{search}%"
        q = q.filter(or_(Order.external_order_id.ilike(like), Customer.name.ilike(like), Order.country.ilike(like), Order.region.ilike(like)))
    if region and region != "All":
        q = q.filter(Order.region == region)
    if channel and channel != "All":
        q = q.filter(Order.sales_channel == channel)
    if status and status != "All":
        q = q.filter(Order.status == status)
    if payment_status and payment_status != "All":
        q = q.filter(Order.payment_status == payment_status)
    if start_date:
        q = q.filter(Order.order_date >= start_date)
    if end_date:
        q = q.filter(Order.order_date <= end_date)

    total = q.count()
    sort_col = getattr(Order, sort_by)
    q = q.order_by(desc(sort_col) if sort_dir == "desc" else asc(sort_col))
    rows = q.offset((page - 1) * page_size).limit(page_size).all()

    items = [
        {
            "id": o.id,
            "external_order_id": o.external_order_id,
            "order_date": o.order_date.isoformat(),
            "customer_name": c_name or "Enterprise Customer",
            "region": o.region,
            "country": o.country,
            "sales_channel": o.sales_channel,
            "status": o.status,
            "payment_status": o.payment_status,
            "gross_amount": round(float(o.gross_amount), 2),
            "discount_amount": round(float(o.discount_amount), 2),
            "tax_amount": round(float(o.tax_amount), 2),
            "shipping_cost": round(float(o.shipping_cost), 2),
            "refund_amount": round(float(o.refund_amount), 2),
            "net_revenue": round(float(o.net_revenue), 2),
            "cogs_amount": round(float(o.cogs_amount), 2) if o.cogs_amount is not None else None,
            "payment_amount": round(float(o.payment_amount), 2),
            "is_recurring": bool(o.is_recurring),
            "is_duplicate_flag": bool(o.is_duplicate_flag),
        }
        for o, c_name in rows
    ]
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
    }


@router.get("/export")
def export_transactions_csv(
    dataset_id: Optional[str] = None,
    search: str = Query("", max_length=120),
    region: Optional[str] = None,
    status: Optional[str] = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ds = get_active_dataset(db, ctx.workspace_id, dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="No active dataset.")

    q = (
        db.query(Order, Customer.name.label("customer_name"))
        .outerjoin(Customer, Order.customer_id == Customer.id)
        .filter(Order.workspace_id == ctx.workspace_id, Order.dataset_id == ds.id)
    )
    if search:
        like = f"%{search}%"
        q = q.filter(or_(Order.external_order_id.ilike(like), Customer.name.ilike(like)))
    if region and region != "All":
        q = q.filter(Order.region == region)
    if status and status != "All":
        q = q.filter(Order.status == status)

    rows = q.order_by(desc(Order.order_date)).limit(5000).all()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Order ID", "Date", "Customer", "Region", "Country", "Channel", "Status", "Payment Status", "Gross", "Discount", "Refund", "Net Revenue", "COGS"])
    for o, c_name in rows:
        w.writerow([
            sanitize_spreadsheet_cell(o.external_order_id),
            o.order_date.isoformat(),
            sanitize_spreadsheet_cell(c_name or ""),
            sanitize_spreadsheet_cell(o.region),
            sanitize_spreadsheet_cell(o.country),
            sanitize_spreadsheet_cell(o.sales_channel),
            o.status,
            o.payment_status,
            round(float(o.gross_amount), 2),
            round(float(o.discount_amount), 2),
            round(float(o.refund_amount), 2),
            round(float(o.net_revenue), 2),
            round(float(o.cogs_amount), 2) if o.cogs_amount is not None else "",
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="revenueiq_transactions.csv"'},
    )


@router.get("/{order_id}")
def get_transaction_detail(
    order_id: str,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    o = db.query(Order).filter(Order.id == order_id, Order.workspace_id == ctx.workspace_id).first()
    if not o:
        raise HTTPException(status_code=404, detail="Transaction not found.")
    cust = db.query(Customer).filter(Customer.id == o.customer_id).first() if o.customer_id else None
    items = db.query(OrderItem).filter(OrderItem.order_id == o.id).all()
    return {
        "id": o.id,
        "external_order_id": o.external_order_id,
        "order_date": o.order_date.isoformat(),
        "customer_name": cust.name if cust else "Enterprise Customer",
        "customer_email": cust.email if cust else "",
        "region": o.region,
        "country": o.country,
        "sales_channel": o.sales_channel,
        "status": o.status,
        "payment_status": o.payment_status,
        "gross_amount": round(float(o.gross_amount), 2),
        "discount_amount": round(float(o.discount_amount), 2),
        "tax_amount": round(float(o.tax_amount), 2),
        "shipping_cost": round(float(o.shipping_cost), 2),
        "refund_amount": round(float(o.refund_amount), 2),
        "net_revenue": round(float(o.net_revenue), 2),
        "payment_amount": round(float(o.payment_amount), 2),
        "cogs_amount": round(float(o.cogs_amount), 2) if o.cogs_amount is not None else None,
        "notes": o.notes,
        "items": [
            {
                "product_name": i.product_name,
                "category": i.category_name,
                "quantity": i.quantity,
                "unit_price": round(float(i.unit_price), 2),
                "discount_amount": round(float(i.discount_amount), 2),
                "line_revenue": round(float(i.line_revenue), 2),
            }
            for i in items
        ],
    }
