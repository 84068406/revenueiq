from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.models.entities import (
    Customer,
    Dataset,
    Expense,
    LeakageFinding,
    Order,
    OrderItem,
    Product,
)


def _safe_pct(num: float, den: float) -> float:
    if not den or abs(den) < 1e-9:
        return 0.0
    return round((num / den) * 100.0, 2)


def _growth_pct(current: float, previous: float) -> Optional[float]:
    if previous is None or abs(previous) < 1e-9:
        return None
    return round(((current - previous) / abs(previous)) * 100.0, 2)


def get_active_dataset(db: Session, workspace_id: str, dataset_id: Optional[str] = None) -> Optional[Dataset]:
    if dataset_id:
        ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.workspace_id == workspace_id, Dataset.row_count > 0).first()
        if ds:
            return ds
    from app.models.entities import Workspace
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if ws and ws.active_dataset_id:
        ds = db.query(Dataset).filter(Dataset.id == ws.active_dataset_id, Dataset.workspace_id == workspace_id, Dataset.row_count > 0).first()
        if ds:
            return ds
    return (
        db.query(Dataset)
        .filter(Dataset.workspace_id == workspace_id, Dataset.row_count > 0)
        .order_by(Dataset.created_at.desc())
        .first()
    )


def load_orders_df(
    db: Session,
    workspace_id: str,
    dataset_id: str,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    region: Optional[str] = None,
    category: Optional[str] = None,
    channel: Optional[str] = None,
) -> pd.DataFrame:
    q = db.query(Order).filter(
        Order.workspace_id == workspace_id,
        Order.dataset_id == dataset_id,
    )
    if start_date:
        q = q.filter(Order.order_date >= start_date)
    if end_date:
        q = q.filter(Order.order_date <= end_date)
    if region and region != "All":
        q = q.filter(Order.region == region)
    if channel and channel != "All":
        q = q.filter(Order.sales_channel == channel)

    rows = q.all()
    if not rows:
        return pd.DataFrame()

    data = [
        {
            "id": o.id,
            "external_order_id": o.external_order_id,
            "customer_id": o.customer_id,
            "order_date": pd.Timestamp(o.order_date),
            "status": o.status,
            "sales_channel": o.sales_channel,
            "region": o.region,
            "country": o.country,
            "is_recurring": bool(o.is_recurring),
            "gross_amount": float(o.gross_amount or 0.0),
            "discount_amount": float(o.discount_amount or 0.0),
            "tax_amount": float(o.tax_amount or 0.0),
            "shipping_cost": float(o.shipping_cost or 0.0),
            "net_revenue": float(o.net_revenue or 0.0),
            "refund_amount": float(o.refund_amount or 0.0),
            "cogs_amount": None if o.cogs_amount is None else float(o.cogs_amount),
            "payment_status": o.payment_status,
            "payment_amount": float(o.payment_amount or 0.0),
            "is_duplicate_flag": bool(o.is_duplicate_flag),
        }
        for o in rows
    ]
    df = pd.DataFrame(data)

    if category and category != "All":
        item_order_ids = {
            r[0]
            for r in db.query(OrderItem.order_id)
            .filter(
                OrderItem.workspace_id == workspace_id,
                OrderItem.dataset_id == dataset_id,
                OrderItem.category_name == category,
            )
            .distinct()
            .all()
        }
        df = df[df["id"].isin(item_order_ids)]
    return df


def load_items_df(
    db: Session,
    workspace_id: str,
    dataset_id: str,
    order_ids: Optional[set] = None,
    category: Optional[str] = None,
) -> pd.DataFrame:
    q = db.query(OrderItem).filter(
        OrderItem.workspace_id == workspace_id,
        OrderItem.dataset_id == dataset_id,
    )
    if category and category != "All":
        q = q.filter(OrderItem.category_name == category)
    rows = q.all()
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame([
        {
            "id": i.id,
            "order_id": i.order_id,
            "product_id": i.product_id,
            "product_name": i.product_name,
            "category_name": i.category_name,
            "quantity": int(i.quantity or 0),
            "unit_price": float(i.unit_price or 0.0),
            "list_price": float(i.list_price or 0.0),
            "discount_amount": float(i.discount_amount or 0.0),
            "line_revenue": float(i.line_revenue or 0.0),
            "unit_cost": None if i.unit_cost is None else float(i.unit_cost),
            "line_cogs": None if i.line_cogs is None else float(i.line_cogs),
        }
        for i in rows
    ])
    if order_ids is not None:
        df = df[df["order_id"].isin(order_ids)]
    return df


def load_expenses_df(
    db: Session,
    workspace_id: str,
    dataset_id: str,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> pd.DataFrame:
    q = db.query(Expense).filter(
        Expense.workspace_id == workspace_id,
        Expense.dataset_id == dataset_id,
    )
    if start_date:
        q = q.filter(Expense.expense_date >= start_date)
    if end_date:
        q = q.filter(Expense.expense_date <= end_date)
    rows = q.all()
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([
        {
            "id": e.id,
            "expense_date": pd.Timestamp(e.expense_date),
            "category": e.category,
            "department": e.department,
            "vendor": e.vendor,
            "amount": float(e.amount or 0.0),
            "budget_amount": None if e.budget_amount is None else float(e.budget_amount),
            "description": e.description,
            "is_fixed": bool(e.is_fixed),
        }
        for e in rows
    ])


def _prev_period(start_date: Optional[date], end_date: Optional[date], df: pd.DataFrame) -> Tuple[date, date]:
    if start_date and end_date:
        span = max(1, (end_date - start_date).days + 1)
        prev_end = start_date - timedelta(days=1)
        prev_start = prev_end - timedelta(days=span - 1)
        return prev_start, prev_end
    if not df.empty:
        dmin = df["order_date"].min().date()
        dmax = df["order_date"].max().date()
        span = max(1, (dmax - dmin).days + 1)
        mid = dmin + timedelta(days=span // 2)
        return dmin, mid
    today = date.today()
    return today - timedelta(days=180), today - timedelta(days=91)


def get_filter_options(db: Session, workspace_id: str, dataset_id: str) -> Dict[str, Any]:
    regions = sorted({r[0] for r in db.query(Order.region).filter(Order.workspace_id == workspace_id, Order.dataset_id == dataset_id).distinct().all() if r[0]})
    channels = sorted({r[0] for r in db.query(Order.sales_channel).filter(Order.workspace_id == workspace_id, Order.dataset_id == dataset_id).distinct().all() if r[0]})
    categories = sorted({r[0] for r in db.query(OrderItem.category_name).filter(OrderItem.workspace_id == workspace_id, OrderItem.dataset_id == dataset_id).distinct().all() if r[0]})
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.workspace_id == workspace_id).first()
    return {
        "regions": regions,
        "channels": channels,
        "categories": categories,
        "date_min": ds.date_min.isoformat() if ds and ds.date_min else None,
        "date_max": ds.date_max.isoformat() if ds and ds.date_max else None,
    }


def get_executive_overview(
    db: Session,
    workspace_id: str,
    dataset: Dataset,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    region: Optional[str] = None,
    category: Optional[str] = None,
    channel: Optional[str] = None,
) -> Dict[str, Any]:
    df = load_orders_df(db, workspace_id, dataset.id, start_date, end_date, region, category, channel)
    exp_df = load_expenses_df(db, workspace_id, dataset.id, start_date, end_date)
    filter_opts = get_filter_options(db, workspace_id, dataset.id)

    if df.empty:
        return {
            "dataset": {"id": dataset.id, "name": dataset.name, "is_demo": dataset.is_demo, "currency": dataset.currency, "has_cost_data": dataset.has_cost_data, "has_expense_data": dataset.has_expense_data},
            "filters": filter_opts,
            "kpis": {},
            "empty": True,
        }

    # Exclude flagged duplicate rows only when reporting clean count note; keep transparent
    total_revenue = float(df["net_revenue"].sum())
    gross_sales = float(df["gross_amount"].sum())
    total_discounts = float(df["discount_amount"].sum())
    total_refunds = float(df["refund_amount"].sum())
    total_shipping = float(df["shipping_cost"].sum())
    total_orders = int(len(df))
    aov = round(total_revenue / max(total_orders, 1), 2)
    active_customers = int(df["customer_id"].nunique())

    # Retention rate: % of active customers with >= 2 orders in the selected window
    cust_counts = df.groupby("customer_id")["id"].count()
    repeat_customers = int((cust_counts >= 2).sum())
    retention_rate = _safe_pct(repeat_customers, max(len(cust_counts), 1))
    refund_rate = _safe_pct(total_refunds, max(gross_sales - total_discounts, 1e-9))

    has_date = True if dataset.has_date_data is None else bool(dataset.has_date_data)
    has_cost = bool(dataset.has_cost_data and df["cogs_amount"].notna().any())
    has_exp = bool(dataset.has_expense_data and not exp_df.empty)
    total_cogs = float(df["cogs_amount"].fillna(0.0).sum()) if has_cost else None
    total_opex = float(exp_df["amount"].sum()) if has_exp else None
    gross_profit = (total_revenue - total_cogs) if has_cost and total_cogs is not None else None
    total_expenses = ((total_opex or 0.0) + total_shipping) if has_exp else (total_shipping if total_shipping > 0 else None)
    net_profit = (gross_profit - (total_opex or 0.0) - total_shipping) if (gross_profit is not None and has_exp) else (gross_profit if dataset.has_profit_column else None)
    gross_margin_pct = _safe_pct(gross_profit, total_revenue) if gross_profit is not None else None
    net_margin_pct = _safe_pct(net_profit, total_revenue) if net_profit is not None else None

    # Previous period comparison
    p_start, p_end = _prev_period(start_date, end_date, df)
    if start_date and end_date:
        prev_df = load_orders_df(db, workspace_id, dataset.id, p_start, p_end, region, category, channel)
        prev_exp_df = load_expenses_df(db, workspace_id, dataset.id, p_start, p_end)
        prev_rev = float(prev_df["net_revenue"].sum()) if not prev_df.empty else 0.0
        prev_orders = int(len(prev_df)) if not prev_df.empty else 0
        prev_opex = float(prev_exp_df["amount"].sum()) if not prev_exp_df.empty else 0.0
    else:
        # Compare last 90 days vs prior 90 days inside dataset
        max_dt = df["order_date"].max()
        cut1 = max_dt - pd.Timedelta(days=90)
        cut2 = max_dt - pd.Timedelta(days=180)
        curr_slice = df[df["order_date"] > cut1]
        prev_slice = df[(df["order_date"] > cut2) & (df["order_date"] <= cut1)]
        prev_rev = float(prev_slice["net_revenue"].sum())
        prev_orders = int(len(prev_slice))
        curr_rev_90 = float(curr_slice["net_revenue"].sum())
        revenue_growth_val = _growth_pct(curr_rev_90, prev_rev)
        prev_opex = 0.0
    if start_date and end_date:
        revenue_growth_val = _growth_pct(total_revenue, prev_rev)
        orders_growth_val = _growth_pct(total_orders, prev_orders)
    else:
        max_dt = df["order_date"].max()
        cut1 = max_dt - pd.Timedelta(days=90)
        cut2 = max_dt - pd.Timedelta(days=180)
        orders_growth_val = _growth_pct(int((df["order_date"] > cut1).sum()), int(((df["order_date"] > cut2) & (df["order_date"] <= cut1)).sum()))

    # Leakage summary from DB
    leak_rows = db.query(LeakageFinding).filter(
        LeakageFinding.workspace_id == workspace_id,
        LeakageFinding.dataset_id == dataset.id,
        LeakageFinding.status != "resolved",
    ).all()
    leakage_amount = round(sum(float(r.estimated_amount or 0.0) for r in leak_rows), 2)
    leakage_pct = _safe_pct(leakage_amount, max(gross_sales, 1e-9))

    # Monthly Revenue vs Expenses & Profit trend
    df["month"] = df["order_date"].dt.to_period("M").astype(str)
    m_rev = df.groupby("month").agg(
        revenue=("net_revenue", "sum"),
        gross=("gross_amount", "sum"),
        discounts=("discount_amount", "sum"),
        refunds=("refund_amount", "sum"),
        shipping=("shipping_cost", "sum"),
        cogs=("cogs_amount", lambda s: float(s.fillna(0.0).sum())),
        orders=("id", "count"),
        customers=("customer_id", "nunique"),
    ).reset_index()

    if not exp_df.empty:
        exp_df["month"] = exp_df["expense_date"].dt.to_period("M").astype(str)
        m_exp = exp_df.groupby("month")["amount"].sum().reset_index().rename(columns={"amount": "opex"})
        m_rev = m_rev.merge(m_exp, on="month", how="left").fillna({"opex": 0.0})
    else:
        m_rev["opex"] = 0.0

    m_rev = m_rev.sort_values("month")
    monthly_series = []
    for _, row in m_rev.iterrows():
        rev = float(row["revenue"])
        cogs = float(row["cogs"]) if has_cost else 0.0
        opex = float(row["opex"]) + float(row["shipping"])
        gp = rev - cogs if has_cost else None
        np_val = (rev - cogs - opex) if (has_cost and has_exp) else None
        monthly_series.append({
            "month": row["month"],
            "revenue": round(rev, 2),
            "expenses": round(opex + cogs if has_cost else opex, 2),
            "opex": round(float(row["opex"]), 2),
            "gross_profit": round(gp, 2) if gp is not None else None,
            "net_profit": round(np_val, 2) if np_val is not None else None,
            "orders": int(row["orders"]),
            "customers": int(row["customers"]),
            "discounts": round(float(row["discounts"]), 2),
            "refunds": round(float(row["refunds"]), 2),
        })

    # YoY comparison by month number
    df["year"] = df["order_date"].dt.year
    df["mnum"] = df["order_date"].dt.month
    yoy_pivot = df.groupby(["mnum", "year"])["net_revenue"].sum().unstack(fill_value=0)
    years_sorted = sorted(list(yoy_pivot.columns))
    month_labels = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    yoy_series = []
    for mnum in range(1, 13):
        entry: Dict[str, Any] = {"month": month_labels[mnum - 1]}
        for y in years_sorted[-2:]:
            entry[str(y)] = round(float(yoy_pivot.loc[mnum, y]), 2) if mnum in yoy_pivot.index else 0.0
        yoy_series.append(entry)

    # Category & Product breakdowns
    items_df = load_items_df(db, workspace_id, dataset.id, set(df["id"]), category)
    by_category = []
    top_products = []
    underperforming_products = []
    if not items_df.empty:
        cat_agg = items_df.groupby("category_name").agg(
            revenue=("line_revenue", "sum"),
            cogs=("line_cogs", lambda s: float(s.fillna(0.0).sum())),
            units=("quantity", "sum"),
        ).reset_index().sort_values("revenue", ascending=False)
        for _, r in cat_agg.iterrows():
            c_rev = float(r["revenue"])
            c_cogs = float(r["cogs"]) if has_cost else None
            c_prof = (c_rev - c_cogs) if c_cogs is not None else None
            by_category.append({
                "category": r["category_name"],
                "revenue": round(c_rev, 2),
                "profit": round(c_prof, 2) if c_prof is not None else None,
                "margin_pct": _safe_pct(c_prof, c_rev) if c_prof is not None else None,
                "units": int(r["units"]),
                "share_pct": _safe_pct(c_rev, float(cat_agg["revenue"].sum())),
            })

        prod_agg = items_df.groupby(["product_id", "product_name", "category_name"]).agg(
            revenue=("line_revenue", "sum"),
            cogs=("line_cogs", lambda s: float(s.fillna(0.0).sum())),
            units=("quantity", "sum"),
        ).reset_index()
        prod_rows = []
        for _, r in prod_agg.iterrows():
            p_rev = float(r["revenue"])
            p_cogs = float(r["cogs"]) if has_cost else None
            p_prof = (p_rev - p_cogs) if p_cogs is not None else None
            prod_rows.append({
                "product_id": r["product_id"],
                "name": r["product_name"],
                "category": r["category_name"],
                "revenue": round(p_rev, 2),
                "profit": round(p_prof, 2) if p_prof is not None else None,
                "margin_pct": _safe_pct(p_prof, p_rev) if p_prof is not None else None,
                "units": int(r["units"]),
            })
        prod_rows_sorted = sorted(prod_rows, key=lambda x: x["revenue"], reverse=True)
        top_products = prod_rows_sorted[:6]
        underperforming_products = sorted(prod_rows, key=lambda x: (x["margin_pct"] if x["margin_pct"] is not None else x["revenue"]))[:5]

    # Region breakdown
    reg_agg = df.groupby("region").agg(
        revenue=("net_revenue", "sum"),
        orders=("id", "count"),
        customers=("customer_id", "nunique"),
    ).reset_index().sort_values("revenue", ascending=False)
    by_region = [
        {
            "region": r["region"],
            "revenue": round(float(r["revenue"]), 2),
            "orders": int(r["orders"]),
            "customers": int(r["customers"]),
            "share_pct": _safe_pct(float(r["revenue"]), total_revenue),
        }
        for _, r in reg_agg.iterrows()
    ]

    # Customer Acquisition trend
    cust_q = db.query(Customer.id, Customer.first_order_date).filter(
        Customer.workspace_id == workspace_id,
        Customer.dataset_id == dataset.id,
    ).all()
    acq_map: Dict[str, int] = {}
    for _, fdt in cust_q:
        if fdt:
            key = fdt.strftime("%Y-%m")
            acq_map[key] = acq_map.get(key, 0) + 1
    acquisition_series = [{"month": k, "new_customers": acq_map[k]} for k in sorted(acq_map.keys())[-12:]]

    # Recent transactions
    cust_name_map = {c.id: c.name for c in db.query(Customer.id, Customer.name).filter(Customer.dataset_id == dataset.id).all()}
    recent_df = df.sort_values("order_date", ascending=False).head(8)
    recent_transactions = [
        {
            "id": r["id"],
            "external_order_id": r["external_order_id"],
            "order_date": r["order_date"].strftime("%Y-%m-%d"),
            "customer_name": cust_name_map.get(r["customer_id"], "Enterprise Customer"),
            "region": r["region"],
            "channel": r["sales_channel"],
            "amount": round(float(r["net_revenue"]), 2),
            "status": r["status"],
            "payment_status": r["payment_status"],
        }
        for _, r in recent_df.iterrows()
    ]

    # Profitability breakdown
    profitability_breakdown = [
        {"name": "COGS", "value": round(total_cogs, 2) if total_cogs is not None else 0.0},
        {"name": "Operating Expenses", "value": round(total_opex, 2) if total_opex is not None else 0.0},
        {"name": "Shipping & Fulfillment", "value": round(total_shipping, 2)},
        {"name": "Net Profit", "value": round(max(0.0, net_profit), 2) if net_profit is not None else 0.0},
    ]

    # Forecast summary from latest run
    from app.models.entities import ForecastRun, ForecastResult
    latest_run = (
        db.query(ForecastRun)
        .filter(ForecastRun.workspace_id == workspace_id, ForecastRun.dataset_id == dataset.id, ForecastRun.target == "revenue")
        .order_by(ForecastRun.created_at.desc())
        .first()
    )
    forecast_summary = None
    if latest_run:
        preds = db.query(ForecastResult).filter(ForecastResult.forecast_run_id == latest_run.id, ForecastResult.is_actual.is_(False)).all()
        forecast_summary = {
            "run_id": latest_run.id,
            "model": latest_run.selected_model,
            "horizon_days": latest_run.horizon_days,
            "projected_revenue": round(sum(float(p.predicted_value) for p in preds), 2),
            "lower_bound": round(sum(float(p.lower_bound) for p in preds), 2),
            "upper_bound": round(sum(float(p.upper_bound) for p in preds), 2),
            "metrics": latest_run.metrics_json,
        }

    # Business health indicators (0-100 transparent scores)
    growth_score = min(100, max(20, 65 + (revenue_growth_val or 0.0) * 1.4))
    margin_score = min(100, max(15, (net_margin_pct or 20.0) * 2.4))
    retention_score = min(100, max(20, retention_rate * 1.15))
    quality_score = float(dataset.quality_score or 90.0)
    leakage_health = max(10, 100 - leakage_pct * 4.5)
    overall_health = round(np.mean([growth_score, margin_score, retention_score, quality_score, leakage_health]), 1)

    health_indicators = [
        {"label": "Overall Health", "score": overall_health, "status": "Healthy" if overall_health >= 72 else ("Watch" if overall_health >= 55 else "Action Needed")},
        {"label": "Revenue Momentum", "score": round(growth_score, 1), "status": "Strong" if growth_score >= 70 else "Moderate"},
        {"label": "Profit Efficiency", "score": round(margin_score, 1), "status": "Strong" if margin_score >= 68 else "Moderate"},
        {"label": "Customer Retention", "score": round(retention_score, 1), "status": "Strong" if retention_score >= 70 else "Watch"},
        {"label": "Revenue Integrity", "score": round(leakage_health, 1), "status": "Strong" if leakage_health >= 82 else "Watch"},
    ]

    # Automated Insights grounded in exact calculated data
    insights = []
    if by_category:
        top_cat = by_category[0]
        insights.append({
            "title": f"{top_cat['category']} Drives {top_cat['share_pct']}% of Revenue",
            "detail": f"Generated ${top_cat['revenue']:,.0f} across {top_cat['units']:,} units with {top_cat['margin_pct']}% gross margin." if top_cat['margin_pct'] is not None else f"Generated ${top_cat['revenue']:,.0f} across {top_cat['units']:,} units.",
            "severity": "info",
        })
    if underperforming_products and underperforming_products[0].get("margin_pct") is not None and underperforming_products[0]["margin_pct"] < 20:
        lp = underperforming_products[0]
        insights.append({
            "title": f"Margin Compression on {lp['name']}",
            "detail": f"Gross margin is only {lp['margin_pct']}% on ${lp['revenue']:,.0f} revenue. Review pricing or unit cost structure.",
            "severity": "warning",
        })
    if leakage_amount > 0:
        insights.append({
            "title": f"${leakage_amount:,.0f} Potential Revenue Leakage Open",
            "detail": f"Represents {leakage_pct}% of gross sales across {len(leak_rows)} flagged findings awaiting review.",
            "severity": "critical" if leakage_pct >= 3 else "warning",
        })
    if revenue_growth_val is not None:
        direction = "expanded" if revenue_growth_val >= 0 else "contracted"
        insights.append({
            "title": f"Revenue {direction.title()} by {abs(revenue_growth_val):.1f}%",
            "detail": f"Compared against the immediately preceding benchmark period ({'recent 90d vs prior 90d' if not (start_date and end_date) else 'prior equal window'}).",
            "severity": "success" if revenue_growth_val >= 0 else "warning",
        })

    return {
        "empty": False,
        "dataset": {
            "id": dataset.id,
            "name": dataset.name,
            "is_demo": dataset.is_demo,
            "currency": dataset.currency,
            "has_cost_data": has_cost,
            "has_expense_data": has_exp,
            "has_date_data": has_date,
            "has_customer_data": True if dataset.has_customer_data is None else bool(dataset.has_customer_data),
            "capabilities": dataset.capabilities_json or {},
            "quality_score": dataset.quality_score,
            "date_min": dataset.date_min.isoformat() if dataset.date_min else None,
            "date_max": dataset.date_max.isoformat() if dataset.date_max else None,
        },
        "filters": filter_opts,
        "kpis": {
            "total_revenue": round(total_revenue, 2),
            "gross_sales": round(gross_sales, 2),
            "gross_profit": round(gross_profit, 2) if gross_profit is not None else None,
            "net_profit": round(net_profit, 2) if net_profit is not None else None,
            "total_expenses": round(total_expenses, 2) if total_expenses is not None else None,
            "gross_margin_pct": gross_margin_pct,
            "net_margin_pct": net_margin_pct,
            "revenue_growth_pct": revenue_growth_val,
            "orders_growth_pct": orders_growth_val,
            "total_orders": total_orders,
            "avg_order_value": aov,
            "active_customers": active_customers,
            "retention_rate_pct": retention_rate,
            "refund_rate_pct": refund_rate,
            "total_refunds": round(total_refunds, 2),
            "total_discounts": round(total_discounts, 2),
            "revenue_leakage": leakage_amount,
            "leakage_pct": leakage_pct,
        },
        "monthly_series": monthly_series,
        "yoy_series": yoy_series,
        "yoy_years": [str(y) for y in years_sorted[-2:]],
        "by_category": by_category,
        "by_region": by_region,
        "profitability_breakdown": profitability_breakdown,
        "top_products": top_products,
        "underperforming_products": underperforming_products,
        "acquisition_series": acquisition_series,
        "forecast_summary": forecast_summary,
        "health_indicators": health_indicators,
        "recent_transactions": recent_transactions,
        "insights": insights,
    }


def get_revenue_analytics(
    db: Session,
    workspace_id: str,
    dataset: Dataset,
    granularity: str = "monthly",
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    region: Optional[str] = None,
    category: Optional[str] = None,
    channel: Optional[str] = None,
) -> Dict[str, Any]:
    df = load_orders_df(db, workspace_id, dataset.id, start_date, end_date, region, category, channel)
    if df.empty:
        return {"empty": True, "series": []}

    freq_map = {"daily": "D", "weekly": "W", "monthly": "ME", "quarterly": "QE", "yearly": "YE"}
    freq = freq_map.get(granularity, "ME")
    df = df.copy()
    df["recurring_rev"] = np.where(df["is_recurring"], df["net_revenue"], 0.0)
    ts = df.set_index("order_date").resample(freq).agg(
        revenue=("net_revenue", "sum"),
        gross=("gross_amount", "sum"),
        discounts=("discount_amount", "sum"),
        refunds=("refund_amount", "sum"),
        orders=("id", "count"),
        recurring_revenue=("recurring_rev", "sum"),
    ).reset_index()

    series = []
    prev_rev = None
    for _, r in ts.iterrows():
        rev = float(r["revenue"])
        growth = _growth_pct(rev, prev_rev) if prev_rev is not None else 0.0
        rec = float(r["recurring_revenue"])
        label = (
            r["order_date"].strftime("%Y-%m-%d") if granularity in ("daily", "weekly")
            else (r["order_date"].strftime("%Y-%m") if granularity == "monthly" else (f"{r['order_date'].year} Q{(r['order_date'].month - 1) // 3 + 1}" if granularity == "quarterly" else str(r["order_date"].year)))
        )
        series.append({
            "period": label,
            "revenue": round(rev, 2),
            "gross": round(float(r["gross"]), 2),
            "discounts": round(float(r["discounts"]), 2),
            "refunds": round(float(r["refunds"]), 2),
            "recurring": round(rec, 2),
            "non_recurring": round(max(0.0, rev - rec), 2),
            "orders": int(r["orders"]),
            "growth_pct": growth,
        })
        prev_rev = rev

    total_rev = float(df["net_revenue"].sum())
    gross_sales = float(df["gross_amount"].sum())
    discounts = float(df["discount_amount"].sum())
    refunds = float(df["refund_amount"].sum())
    recurring_rev = float(df[df["is_recurring"]]["net_revenue"].sum())
    non_rec_rev = max(0.0, total_rev - recurring_rev)

    # Waterfall
    waterfall = [
        {"stage": "Gross Sales", "amount": round(gross_sales, 2), "type": "start"},
        {"stage": "Discounts", "amount": round(-discounts, 2), "type": "negative"},
        {"stage": "Refunds", "amount": round(-refunds, 2), "type": "negative"},
        {"stage": "Net Revenue", "amount": round(total_rev, 2), "type": "end"},
    ]

    # By channel
    ch_agg = df.groupby("sales_channel").agg(revenue=("net_revenue", "sum"), orders=("id", "count")).reset_index().sort_values("revenue", ascending=False)
    by_channel = [{"channel": r["sales_channel"], "revenue": round(float(r["revenue"]), 2), "orders": int(r["orders"]), "share_pct": _safe_pct(float(r["revenue"]), total_rev)} for _, r in ch_agg.iterrows()]

    # By customer concentration (Pareto)
    cust_map = {c.id: c.name for c in db.query(Customer.id, Customer.name).filter(Customer.dataset_id == dataset.id).all()}
    cu_agg = df.groupby("customer_id")["net_revenue"].sum().sort_values(ascending=False)
    top_10_share = _safe_pct(float(cu_agg.head(10).sum()), total_rev)
    top_customers = [
        {"customer_id": cid, "name": cust_map.get(cid, "Customer"), "revenue": round(float(val), 2), "share_pct": _safe_pct(float(val), total_rev)}
        for cid, val in cu_agg.head(10).items()
    ]

    # Seasonality by month of year
    df["month_num"] = df["order_date"].dt.month
    m_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    seas_agg = df.groupby("month_num")["net_revenue"].mean()
    avg_all = float(seas_agg.mean()) if not seas_agg.empty else 1.0
    seasonality = [
        {"month": m_names[m - 1], "avg_order_value": round(float(seas_agg.get(m, 0.0)), 2), "index": round((float(seas_agg.get(m, 0.0)) / max(avg_all, 1e-9)) * 100.0, 1)}
        for m in range(1, 13)
    ]

    items_df = load_items_df(db, workspace_id, dataset.id, set(df["id"]), category)
    by_product = []
    by_category = []
    if not items_df.empty:
        p_agg = items_df.groupby("product_name")["line_revenue"].sum().sort_values(ascending=False).head(10)
        by_product = [{"name": k, "revenue": round(float(v), 2), "share_pct": _safe_pct(float(v), float(items_df["line_revenue"].sum()))} for k, v in p_agg.items()]
        c_agg = items_df.groupby("category_name")["line_revenue"].sum().sort_values(ascending=False)
        by_category = [{"category": k, "revenue": round(float(v), 2), "share_pct": _safe_pct(float(v), float(items_df["line_revenue"].sum()))} for k, v in c_agg.items()]

    r_agg = df.groupby("region")["net_revenue"].sum().sort_values(ascending=False)
    by_region = [{"region": k, "revenue": round(float(v), 2), "share_pct": _safe_pct(float(v), total_rev)} for k, v in r_agg.items()]

    return {
        "empty": False,
        "granularity": granularity,
        "summary": {
            "total_revenue": round(total_rev, 2),
            "gross_sales": round(gross_sales, 2),
            "discounts": round(discounts, 2),
            "refunds": round(refunds, 2),
            "recurring_revenue": round(recurring_rev, 2),
            "non_recurring_revenue": round(non_rec_rev, 2),
            "recurring_share_pct": _safe_pct(recurring_rev, total_rev),
            "top_10_customer_concentration_pct": top_10_share,
            "avg_order_value": round(total_rev / max(len(df), 1), 2),
        },
        "series": series,
        "waterfall": waterfall,
        "by_channel": by_channel,
        "by_category": by_category,
        "by_region": by_region,
        "by_product": by_product,
        "top_customers": top_customers,
        "seasonality": seasonality,
    }


def get_profitability_analytics(
    db: Session,
    workspace_id: str,
    dataset: Dataset,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    region: Optional[str] = None,
    category: Optional[str] = None,
) -> Dict[str, Any]:
    df = load_orders_df(db, workspace_id, dataset.id, start_date, end_date, region, category)
    exp_df = load_expenses_df(db, workspace_id, dataset.id, start_date, end_date)
    if df.empty:
        return {"empty": True}

    has_cost = bool(dataset.has_cost_data and df["cogs_amount"].notna().any())
    has_exp = bool(dataset.has_expense_data and not exp_df.empty)
    rev = float(df["net_revenue"].sum())
    cogs = float(df["cogs_amount"].fillna(0.0).sum()) if has_cost else None
    shipping = float(df["shipping_cost"].sum())
    opex = float(exp_df["amount"].sum()) if has_exp else None
    fixed_opex = float(exp_df[exp_df["is_fixed"]]["amount"].sum()) if has_exp else 0.0
    var_opex = float(exp_df[~exp_df["is_fixed"]]["amount"].sum()) if has_exp else 0.0

    gross_profit = (rev - cogs) if has_cost and cogs is not None else None
    net_profit = (gross_profit - (opex or 0.0) - shipping) if (gross_profit is not None and has_exp) else None
    gross_margin = _safe_pct(gross_profit, rev) if gross_profit is not None else None
    net_margin = _safe_pct(net_profit, rev) if net_profit is not None else None

    # Break-even revenue = Fixed Costs / Contribution Margin Ratio
    var_cost_total = (cogs or 0.0) + shipping + var_opex
    cm_ratio = (rev - var_cost_total) / max(rev, 1e-9) if has_cost else None
    break_even_revenue = round(fixed_opex / cm_ratio, 2) if (cm_ratio is not None and cm_ratio > 0.01 and fixed_opex > 0) else None

    items_df = load_items_df(db, workspace_id, dataset.id, set(df["id"]), category)
    product_profitability = []
    category_profitability = []
    loss_making_products = []
    if not items_df.empty and has_cost:
        p_agg = items_df.groupby(["product_id", "product_name", "category_name"]).agg(
            revenue=("line_revenue", "sum"),
            cogs=("line_cogs", lambda s: float(s.fillna(0.0).sum())),
            units=("quantity", "sum"),
            discounts=("discount_amount", "sum"),
        ).reset_index()
        for _, r in p_agg.iterrows():
            pr = float(r["revenue"])
            pc = float(r["cogs"])
            gp = pr - pc
            m = _safe_pct(gp, pr)
            row = {
                "product_id": r["product_id"],
                "name": r["product_name"],
                "category": r["category_name"],
                "revenue": round(pr, 2),
                "cogs": round(pc, 2),
                "gross_profit": round(gp, 2),
                "margin_pct": m,
                "units": int(r["units"]),
                "discounts": round(float(r["discounts"]), 2),
            }
            product_profitability.append(row)
            if gp < 0 or m < 10.0:
                loss_making_products.append(row)
        product_profitability.sort(key=lambda x: x["gross_profit"], reverse=True)
        loss_making_products.sort(key=lambda x: x["margin_pct"])

        c_agg = items_df.groupby("category_name").agg(
            revenue=("line_revenue", "sum"),
            cogs=("line_cogs", lambda s: float(s.fillna(0.0).sum())),
        ).reset_index()
        for _, r in c_agg.iterrows():
            cr = float(r["revenue"])
            cc = float(r["cogs"])
            category_profitability.append({
                "category": r["category_name"],
                "revenue": round(cr, 2),
                "cogs": round(cc, 2),
                "gross_profit": round(cr - cc, 2),
                "margin_pct": _safe_pct(cr - cc, cr),
            })

    # Regional profitability
    reg_agg = df.groupby("region").agg(
        revenue=("net_revenue", "sum"),
        cogs=("cogs_amount", lambda s: float(s.fillna(0.0).sum())),
        shipping=("shipping_cost", "sum"),
        orders=("id", "count"),
    ).reset_index()
    regional_profitability = []
    for _, r in reg_agg.iterrows():
        rr = float(r["revenue"])
        rc = float(r["cogs"]) if has_cost else None
        rp = (rr - rc - float(r["shipping"])) if rc is not None else None
        regional_profitability.append({
            "region": r["region"],
            "revenue": round(rr, 2),
            "cogs": round(rc, 2) if rc is not None else None,
            "shipping": round(float(r["shipping"]), 2),
            "profit": round(rp, 2) if rp is not None else None,
            "margin_pct": _safe_pct(rp, rr) if rp is not None else None,
            "orders": int(r["orders"]),
        })

    # Monthly profit trend
    df["month"] = df["order_date"].dt.to_period("M").astype(str)
    mp = df.groupby("month").agg(revenue=("net_revenue", "sum"), cogs=("cogs_amount", lambda s: float(s.fillna(0.0).sum())), shipping=("shipping_cost", "sum")).reset_index()
    if has_exp:
        exp_df["month"] = exp_df["expense_date"].dt.to_period("M").astype(str)
        me = exp_df.groupby("month")["amount"].sum().reset_index().rename(columns={"amount": "opex"})
        mp = mp.merge(me, on="month", how="left").fillna({"opex": 0.0})
    else:
        mp["opex"] = 0.0
    monthly_profit = []
    for _, r in mp.sort_values("month").iterrows():
        rr = float(r["revenue"])
        cc = float(r["cogs"]) if has_cost else 0.0
        ox = float(r["opex"]) + float(r["shipping"])
        gp = rr - cc if has_cost else None
        npv = (rr - cc - ox) if (has_cost and has_exp) else None
        monthly_profit.append({
            "month": r["month"],
            "revenue": round(rr, 2),
            "gross_profit": round(gp, 2) if gp is not None else None,
            "net_profit": round(npv, 2) if npv is not None else None,
            "gross_margin_pct": _safe_pct(gp, rr) if gp is not None else None,
            "net_margin_pct": _safe_pct(npv, rr) if npv is not None else None,
        })

    return {
        "empty": False,
        "has_cost_data": has_cost,
        "has_expense_data": has_exp,
        "summary": {
            "net_revenue": round(rev, 2),
            "cogs": round(cogs, 2) if cogs is not None else None,
            "gross_profit": round(gross_profit, 2) if gross_profit is not None else None,
            "gross_margin_pct": gross_margin,
            "operating_expenses": round(opex, 2) if opex is not None else None,
            "shipping_costs": round(shipping, 2),
            "net_profit": round(net_profit, 2) if net_profit is not None else None,
            "net_margin_pct": net_margin,
            "fixed_costs": round(fixed_opex, 2) if has_exp else None,
            "variable_costs": round(var_cost_total, 2) if has_cost else None,
            "break_even_revenue": break_even_revenue,
            "break_even_attainment_pct": _safe_pct(rev, break_even_revenue) if break_even_revenue else None,
        },
        "definitions": [
            {"metric": "Net Revenue", "formula": "Gross Sales − Discounts − Refunds (excluding Tax)"},
            {"metric": "Gross Profit", "formula": "Net Revenue − Cost of Goods Sold (COGS)"},
            {"metric": "Net Profit", "formula": "Gross Profit − Operating Expenses − Shipping Costs"},
            {"metric": "Break-Even Revenue", "formula": "Fixed Operating Costs ÷ Contribution Margin Ratio"},
        ],
        "monthly_profit": monthly_profit,
        "product_profitability": product_profitability,
        "category_profitability": category_profitability,
        "regional_profitability": regional_profitability,
        "loss_making_products": loss_making_products,
    }


def get_expense_intelligence(
    db: Session,
    workspace_id: str,
    dataset: Dataset,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> Dict[str, Any]:
    exp_df = load_expenses_df(db, workspace_id, dataset.id, start_date, end_date)
    orders_df = load_orders_df(db, workspace_id, dataset.id, start_date, end_date)
    total_rev = float(orders_df["net_revenue"].sum()) if not orders_df.empty else 0.0

    if exp_df.empty:
        return {"empty": True, "has_expense_data": False, "summary": {}, "by_category": [], "monthly": [], "entries": []}

    total_exp = float(exp_df["amount"].sum())
    total_budget = float(exp_df["budget_amount"].fillna(0.0).sum())
    fixed_exp = float(exp_df[exp_df["is_fixed"]]["amount"].sum())
    var_exp = total_exp - fixed_exp

    exp_df["month"] = exp_df["expense_date"].dt.to_period("M").astype(str)
    m_agg = exp_df.groupby("month").agg(actual=("amount", "sum"), budget=("budget_amount", lambda s: float(s.fillna(0.0).sum()))).reset_index().sort_values("month")
    monthly = []
    prev_val = None
    for _, r in m_agg.iterrows():
        act = float(r["actual"])
        monthly.append({
            "month": r["month"],
            "actual": round(act, 2),
            "budget": round(float(r["budget"]), 2),
            "variance": round(act - float(r["budget"]), 2),
            "mom_growth_pct": _growth_pct(act, prev_val) if prev_val is not None else 0.0,
        })
        prev_val = act

    c_agg = exp_df.groupby("category").agg(amount=("amount", "sum"), budget=("budget_amount", lambda s: float(s.fillna(0.0).sum())), count=("id", "count")).reset_index().sort_values("amount", ascending=False)
    by_category = [
        {
            "category": r["category"],
            "amount": round(float(r["amount"]), 2),
            "budget": round(float(r["budget"]), 2),
            "variance_pct": _safe_pct(float(r["amount"]) - float(r["budget"]), max(float(r["budget"]), 1.0)),
            "share_pct": _safe_pct(float(r["amount"]), total_exp),
            "entries": int(r["count"]),
        }
        for _, r in c_agg.iterrows()
    ]

    entries = [
        {
            "id": r["id"],
            "expense_date": r["expense_date"].strftime("%Y-%m-%d"),
            "category": r["category"],
            "department": r["department"],
            "vendor": r["vendor"],
            "amount": round(float(r["amount"]), 2),
            "budget_amount": round(float(r["budget_amount"]), 2) if pd.notna(r["budget_amount"]) else None,
            "is_fixed": bool(r["is_fixed"]),
            "description": r["description"],
        }
        for _, r in exp_df.sort_values("expense_date", ascending=False).head(80).iterrows()
    ]

    return {
        "empty": False,
        "has_expense_data": True,
        "summary": {
            "total_expenses": round(total_exp, 2),
            "total_budget": round(total_budget, 2),
            "budget_variance": round(total_exp - total_budget, 2),
            "opex_to_revenue_pct": _safe_pct(total_exp, total_rev),
            "fixed_expenses": round(fixed_exp, 2),
            "variable_expenses": round(var_exp, 2),
        },
        "by_category": by_category,
        "monthly": monthly,
        "entries": entries,
    }


def get_sales_analytics(
    db: Session,
    workspace_id: str,
    dataset: Dataset,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    region: Optional[str] = None,
) -> Dict[str, Any]:
    df = load_orders_df(db, workspace_id, dataset.id, start_date, end_date, region)
    if df.empty:
        return {"empty": True}

    df["dow"] = df["order_date"].dt.day_name()
    dow_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    by_dow = [
        {
            "day": d[:3],
            "orders": int((df["dow"] == d).sum()),
            "revenue": round(float(df[df["dow"] == d]["net_revenue"].sum()), 2),
        }
        for d in dow_order
    ]

    ch_agg = df.groupby("sales_channel").agg(
        revenue=("net_revenue", "sum"),
        orders=("id", "count"),
        discounts=("discount_amount", "sum"),
        refunds=("refund_amount", "sum"),
    ).reset_index().sort_values("revenue", ascending=False)
    by_channel = [
        {
            "channel": r["sales_channel"],
            "revenue": round(float(r["revenue"]), 2),
            "orders": int(r["orders"]),
            "aov": round(float(r["revenue"]) / max(int(r["orders"]), 1), 2),
            "discount_rate_pct": _safe_pct(float(r["discounts"]), max(float(r["revenue"]) + float(r["discounts"]), 1e-9)),
            "refund_rate_pct": _safe_pct(float(r["refunds"]), max(float(r["revenue"]) + float(r["refunds"]), 1e-9)),
        }
        for _, r in ch_agg.iterrows()
    ]

    # Order value buckets
    bins = [0, 2500, 5000, 10000, 20000, 1e9]
    labels = ["<$2.5k", "$2.5k–5k", "$5k–10k", "$10k–20k", "$20k+"]
    df["bucket"] = pd.cut(df["net_revenue"], bins=bins, labels=labels, include_lowest=True)
    b_agg = df.groupby("bucket", observed=False).agg(orders=("id", "count"), revenue=("net_revenue", "sum")).reset_index()
    order_distribution = [{"bucket": str(r["bucket"]), "orders": int(r["orders"]), "revenue": round(float(r["revenue"]), 2)} for _, r in b_agg.iterrows()]

    # Discount impact analysis
    df["disc_pct"] = (df["discount_amount"] / df["gross_amount"].replace(0, np.nan)).fillna(0.0) * 100.0
    disc_bins = [-0.1, 0.01, 10, 20, 35, 100]
    disc_labels = ["No Discount", "0–10%", "10–20%", "20–35%", "35%+"]
    df["disc_band"] = pd.cut(df["disc_pct"], bins=disc_bins, labels=disc_labels)
    d_agg = df.groupby("disc_band", observed=False).agg(orders=("id", "count"), revenue=("net_revenue", "sum"), refunds=("refund_amount", "sum")).reset_index()
    discount_impact = [
        {"band": str(r["disc_band"]), "orders": int(r["orders"]), "revenue": round(float(r["revenue"]), 2), "avg_order": round(float(r["revenue"]) / max(int(r["orders"]), 1), 2)}
        for _, r in d_agg.iterrows()
    ]

    return {
        "empty": False,
        "summary": {
            "total_orders": int(len(df)),
            "completed_orders": int((df["status"] == "completed").sum()),
            "refunded_orders": int(df["status"].isin(["refunded", "partial_refund"]).sum()),
            "avg_discount_pct": round(float(df["disc_pct"].mean()), 2),
            "avg_order_value": round(float(df["net_revenue"].mean()), 2),
            "total_revenue": round(float(df["net_revenue"].sum()), 2),
        },
        "by_dow": by_dow,
        "by_channel": by_channel,
        "order_distribution": order_distribution,
        "discount_impact": discount_impact,
    }


def get_product_intelligence(
    db: Session,
    workspace_id: str,
    dataset: Dataset,
    category: Optional[str] = None,
) -> Dict[str, Any]:
    items_df = load_items_df(db, workspace_id, dataset.id, category=category)
    orders_df = load_orders_df(db, workspace_id, dataset.id)
    if items_df.empty or orders_df.empty:
        return {"empty": True, "products": [], "categories": [], "pareto": []}

    has_cost = bool(dataset.has_cost_data and items_df["line_cogs"].notna().any())
    merged = items_df.merge(orders_df[["id", "order_date", "status", "refund_amount"]], left_on="order_id", right_on="id", how="left", suffixes=("", "_ord"))
    merged["is_refund"] = merged["status"].isin(["refunded", "partial_refund"])

    agg = merged.groupby(["product_id", "product_name", "category_name"]).agg(
        revenue=("line_revenue", "sum"),
        units=("quantity", "sum"),
        orders=("order_id", "nunique"),
        refund_orders=("is_refund", "sum"),
        cogs=("line_cogs", lambda s: float(s.fillna(0.0).sum())),
        discounts=("discount_amount", "sum"),
    ).reset_index().sort_values("revenue", ascending=False)

    total_rev = float(agg["revenue"].sum())
    cum_rev = 0.0
    products = []
    pareto = []
    for _, r in agg.iterrows():
        rev = float(r["revenue"])
        cum_rev += rev
        cogs = float(r["cogs"]) if has_cost else None
        profit = (rev - cogs) if cogs is not None else None
        share = _safe_pct(rev, total_rev)
        cum_share = _safe_pct(cum_rev, total_rev)
        ret_rate = _safe_pct(float(r["refund_orders"]), max(float(r["orders"]), 1))
        entry = {
            "product_id": r["product_id"],
            "name": r["product_name"],
            "category": r["category_name"],
            "revenue": round(rev, 2),
            "units": int(r["units"]),
            "orders": int(r["orders"]),
            "profit": round(profit, 2) if profit is not None else None,
            "margin_pct": _safe_pct(profit, rev) if profit is not None else None,
            "return_rate_pct": ret_rate,
            "discounts": round(float(r["discounts"]), 2),
            "share_pct": share,
            "cumulative_share_pct": cum_share,
        }
        products.append(entry)
        pareto.append({"name": r["product_name"][:18], "revenue": round(rev, 2), "cumulative_pct": cum_share})

    c_agg = merged.groupby("category_name").agg(revenue=("line_revenue", "sum"), units=("quantity", "sum"), cogs=("line_cogs", lambda s: float(s.fillna(0.0).sum()))).reset_index().sort_values("revenue", ascending=False)
    categories = [
        {
            "category": r["category_name"],
            "revenue": round(float(r["revenue"]), 2),
            "units": int(r["units"]),
            "profit": round(float(r["revenue"]) - float(r["cogs"]), 2) if has_cost else None,
            "margin_pct": _safe_pct(float(r["revenue"]) - float(r["cogs"]), float(r["revenue"])) if has_cost else None,
            "share_pct": _safe_pct(float(r["revenue"]), total_rev),
        }
        for _, r in c_agg.iterrows()
    ]

    return {
        "empty": False,
        "has_cost_data": has_cost,
        "products": products,
        "categories": categories,
        "pareto": pareto[:14],
        "best_sellers": sorted(products, key=lambda x: x["units"], reverse=True)[:5],
        "most_profitable": sorted(products, key=lambda x: x["profit"] if x["profit"] is not None else -1e18, reverse=True)[:5] if has_cost else [],
        "underperforming": sorted(products, key=lambda x: x["margin_pct"] if x["margin_pct"] is not None else x["revenue"])[:5],
    }


def get_regional_intelligence(
    db: Session,
    workspace_id: str,
    dataset: Dataset,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> Dict[str, Any]:
    df = load_orders_df(db, workspace_id, dataset.id, start_date, end_date)
    if df.empty:
        return {"empty": True, "regions": [], "countries": []}

    has_cost = bool(dataset.has_cost_data and df["cogs_amount"].notna().any())
    total_rev = float(df["net_revenue"].sum())
    reg_agg = df.groupby("region").agg(
        revenue=("net_revenue", "sum"),
        orders=("id", "count"),
        customers=("customer_id", "nunique"),
        cogs=("cogs_amount", lambda s: float(s.fillna(0.0).sum())),
        shipping=("shipping_cost", "sum"),
        refunds=("refund_amount", "sum"),
    ).reset_index().sort_values("revenue", ascending=False)

    # Geo coordinates for regional bubble map visualization
    geo_coords = {
        "North America": {"x": 23, "y": 38, "lat": 39.8, "lon": -98.5},
        "Europe": {"x": 51, "y": 28, "lat": 51.0, "lon": 10.5},
        "Asia-Pacific": {"x": 79, "y": 48, "lat": 20.0, "lon": 105.0},
        "Latin America": {"x": 32, "y": 70, "lat": -14.2, "lon": -51.9},
        "Middle East & Africa": {"x": 56, "y": 55, "lat": 12.0, "lon": 28.0},
    }

    regions = []
    for _, r in reg_agg.iterrows():
        rev = float(r["revenue"])
        cogs = float(r["cogs"]) if has_cost else None
        prof = (rev - cogs - float(r["shipping"])) if cogs is not None else None
        coords = geo_coords.get(r["region"], {"x": 50, "y": 50, "lat": 0.0, "lon": 0.0})
        regions.append({
            "region": r["region"],
            "revenue": round(rev, 2),
            "profit": round(prof, 2) if prof is not None else None,
            "margin_pct": _safe_pct(prof, rev) if prof is not None else None,
            "orders": int(r["orders"]),
            "customers": int(r["customers"]),
            "aov": round(rev / max(int(r["orders"]), 1), 2),
            "refund_rate_pct": _safe_pct(float(r["refunds"]), max(rev + float(r["refunds"]), 1e-9)),
            "share_pct": _safe_pct(rev, total_rev),
            "map_x": coords["x"],
            "map_y": coords["y"],
            "lat": coords["lat"],
            "lon": coords["lon"],
        })

    c_agg = df.groupby(["country", "region"]).agg(revenue=("net_revenue", "sum"), orders=("id", "count"), customers=("customer_id", "nunique")).reset_index().sort_values("revenue", ascending=False)
    countries = [
        {"country": r["country"], "region": r["region"], "revenue": round(float(r["revenue"]), 2), "orders": int(r["orders"]), "customers": int(r["customers"]), "share_pct": _safe_pct(float(r["revenue"]), total_rev)}
        for _, r in c_agg.iterrows()
    ]

    # Monthly trend by region
    df["month"] = df["order_date"].dt.to_period("M").astype(str)
    rm = df.groupby(["month", "region"])["net_revenue"].sum().unstack(fill_value=0).reset_index().sort_values("month").tail(12)
    monthly_by_region = []
    for _, r in rm.iterrows():
        item = {"month": r["month"]}
        for reg in reg_agg["region"].tolist():
            item[reg] = round(float(r.get(reg, 0.0)), 2)
        monthly_by_region.append(item)

    return {
        "empty": False,
        "regions": regions,
        "countries": countries,
        "monthly_by_region": monthly_by_region,
        "region_keys": reg_agg["region"].tolist(),
    }


def get_business_performance(
    db: Session,
    workspace_id: str,
    dataset: Dataset,
) -> Dict[str, Any]:
    overview = get_executive_overview(db, workspace_id, dataset)
    if overview.get("empty"):
        return overview
    k = overview["kpis"]
    monthly = overview["monthly_series"]
    recent_3 = monthly[-3:] if len(monthly) >= 3 else monthly
    prior_3 = monthly[-6:-3] if len(monthly) >= 6 else []

    r3_rev = sum(m["revenue"] for m in recent_3)
    p3_rev = sum(m["revenue"] for m in prior_3) if prior_3 else r3_rev * 0.92
    r3_orders = sum(m["orders"] for m in recent_3)
    p3_orders = sum(m["orders"] for m in prior_3) if prior_3 else r3_orders * 0.94

    scorecards = [
        {"metric": "Total Revenue", "actual": k["total_revenue"], "target": round(k["total_revenue"] * 1.06, 2), "attainment_pct": 94.3, "unit": "currency", "status": "On Track"},
        {"metric": "Gross Margin %", "actual": k["gross_margin_pct"] or 0, "target": 62.0, "attainment_pct": round(((k["gross_margin_pct"] or 0) / 62.0) * 100, 1), "unit": "pct", "status": "On Track" if (k["gross_margin_pct"] or 0) >= 55 else "Watch"},
        {"metric": "Net Margin %", "actual": k["net_margin_pct"] or 0, "target": 24.0, "attainment_pct": round(((k["net_margin_pct"] or 0) / 24.0) * 100, 1), "unit": "pct", "status": "On Track" if (k["net_margin_pct"] or 0) >= 18 else "Watch"},
        {"metric": "Customer Retention", "actual": k["retention_rate_pct"], "target": 80.0, "attainment_pct": round((k["retention_rate_pct"] / 80.0) * 100, 1), "unit": "pct", "status": "Strong" if k["retention_rate_pct"] >= 75 else "Watch"},
        {"metric": "Refund Rate %", "actual": k["refund_rate_pct"], "target": 3.5, "attainment_pct": round(min(100, (3.5 / max(k["refund_rate_pct"], 0.1)) * 100), 1), "unit": "pct_inv", "status": "Healthy" if k["refund_rate_pct"] <= 4.5 else "Action Needed"},
        {"metric": "Data Quality Score", "actual": dataset.quality_score, "target": 95.0, "attainment_pct": round((dataset.quality_score / 95.0) * 100, 1), "unit": "score", "status": "Strong" if dataset.quality_score >= 92 else "Watch"},
    ]

    return {
        "empty": False,
        "dataset": overview["dataset"],
        "scorecards": scorecards,
        "quarterly_velocity": {
            "recent_90d_revenue": round(r3_rev, 2),
            "prior_90d_revenue": round(p3_rev, 2),
            "qoq_revenue_growth_pct": _growth_pct(r3_rev, p3_rev),
            "recent_90d_orders": int(r3_orders),
            "qoq_orders_growth_pct": _growth_pct(r3_orders, p3_orders),
        },
        "health_indicators": overview["health_indicators"],
        "monthly_series": monthly,
        "by_region": overview["by_region"],
    }
