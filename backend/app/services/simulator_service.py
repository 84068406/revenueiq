from __future__ import annotations

from typing import Any, Dict

from sqlalchemy.orm import Session

from app.schemas.api import SimulationParams
from app.services.analytics_service import load_expenses_df, load_orders_df


def compute_simulation(
    db: Session,
    workspace_id: str,
    dataset_id: str,
    params: SimulationParams,
) -> Dict[str, Any]:
    df = load_orders_df(db, workspace_id, dataset_id)
    exp_df = load_expenses_df(db, workspace_id, dataset_id)

    if df.empty:
        return {"error": "No baseline orders available."}

    # Base annualised run-rate calculated directly from actual dataset
    days_span = max(30, (df["order_date"].max() - df["order_date"].min()).days + 1)
    ann_factor = 365.0 / days_span

    base_gross = float(df["gross_amount"].sum()) * ann_factor
    base_discounts = float(df["discount_amount"].sum()) * ann_factor
    base_refunds = float(df["refund_amount"].sum()) * ann_factor
    base_net_rev = float(df["net_revenue"].sum()) * ann_factor
    base_cogs = float(df["cogs_amount"].fillna(0.0).sum()) * ann_factor
    base_shipping = float(df["shipping_cost"].sum()) * ann_factor
    base_total_exp = float(exp_df["amount"].sum()) * ann_factor if not exp_df.empty else 0.0
    base_marketing = (
        float(exp_df[exp_df["category"].str.lower().str.contains("market", na=False)]["amount"].sum()) * ann_factor
        if not exp_df.empty
        else 0.0
    )
    base_other_opex = max(0.0, base_total_exp - base_marketing)
    base_fixed_exp = (
        float(exp_df[exp_df["is_fixed"]]["amount"].sum()) * ann_factor
        if not exp_df.empty
        else 0.0
    )

    base_gross_profit = base_net_rev - base_cogs
    base_net_profit = base_gross_profit - base_total_exp - base_shipping
    base_margin = (base_net_profit / max(base_net_rev, 1e-9)) * 100.0

    # Transparent volume multiplier (NO implicit elasticity unless explicitly toggled on)
    elasticity_volume_factor = 1.0
    if params.enable_elasticity and params.price_change_pct != 0.0:
        pct_q = params.price_elasticity * (params.price_change_pct / 100.0)
        elasticity_volume_factor = max(0.2, 1.0 + pct_q)

    retention_factor = max(0.5, 1.0 + (params.retention_change_pts / 100.0))
    acquisition_factor = max(0.5, 1.0 + (params.acquisition_change_pct / 100.0) * 0.35)
    growth_factor = max(0.3, 1.0 + (params.growth_rate_pct / 100.0))

    volume_mult = max(0.2, (1.0 + params.volume_change_pct / 100.0) * elasticity_volume_factor * retention_factor * acquisition_factor * growth_factor)
    price_mult = max(0.3, 1.0 + params.price_change_pct / 100.0)

    proj_gross = base_gross * price_mult * volume_mult
    disc_rate_base = base_discounts / max(base_gross, 1e-9)
    proj_disc_rate = max(0.0, min(0.65, disc_rate_base * (1.0 + params.discount_change_pct / 100.0)))
    proj_discounts = proj_gross * proj_disc_rate
    refund_rate_base = base_refunds / max(base_gross - base_discounts, 1e-9)
    proj_refunds = max(0.0, (proj_gross - proj_discounts) * refund_rate_base)
    proj_net_rev = max(0.0, proj_gross - proj_discounts - proj_refunds)

    proj_cogs = max(0.0, base_cogs * volume_mult * (1.0 + params.cogs_change_pct / 100.0))
    proj_shipping = max(0.0, base_shipping * volume_mult * (1.0 + params.shipping_change_pct / 100.0))
    proj_marketing = max(0.0, base_marketing * (1.0 + params.marketing_change_pct / 100.0))
    proj_other_opex = max(0.0, base_other_opex * (1.0 + params.opex_change_pct / 100.0))
    proj_total_exp = proj_marketing + proj_other_opex

    proj_gross_profit = proj_net_rev - proj_cogs
    proj_net_profit = proj_gross_profit - proj_total_exp - proj_shipping
    proj_margin = (proj_net_profit / max(proj_net_rev, 1e-9)) * 100.0

    # Break-even revenue
    proj_fixed = max(0.0, base_fixed_exp * (1.0 + params.opex_change_pct / 100.0))
    proj_var = proj_cogs + proj_shipping + max(0.0, proj_total_exp - proj_fixed)
    cm_ratio = (proj_net_rev - proj_var) / max(proj_net_rev, 1e-9)
    break_even = (proj_fixed / cm_ratio) if cm_ratio > 0.01 else None

    return {
        "basis": f"Annualized run-rate derived from {days_span} days of actual dataset history",
        "elasticity_applied": bool(params.enable_elasticity),
        "baseline": {
            "revenue": round(base_net_rev, 2),
            "expenses": round(base_total_exp + base_shipping, 2),
            "cogs": round(base_cogs, 2),
            "gross_profit": round(base_gross_profit, 2),
            "net_profit": round(base_net_profit, 2),
            "profit_margin_pct": round(base_margin, 2),
        },
        "projected": {
            "revenue": round(proj_net_rev, 2),
            "gross_sales": round(proj_gross, 2),
            "discounts": round(proj_discounts, 2),
            "refunds": round(proj_refunds, 2),
            "cogs": round(proj_cogs, 2),
            "opex": round(proj_total_exp, 2),
            "shipping": round(proj_shipping, 2),
            "expenses": round(proj_total_exp + proj_shipping, 2),
            "gross_profit": round(proj_gross_profit, 2),
            "net_profit": round(proj_net_profit, 2),
            "profit_margin_pct": round(proj_margin, 2),
            "break_even_revenue": round(break_even, 2) if break_even else None,
        },
        "impact": {
            "revenue_delta": round(proj_net_rev - base_net_rev, 2),
            "revenue_delta_pct": round(((proj_net_rev - base_net_rev) / max(base_net_rev, 1e-9)) * 100.0, 2),
            "net_profit_delta": round(proj_net_profit - base_net_profit, 2),
            "margin_delta_pts": round(proj_margin - base_margin, 2),
            "volume_multiplier": round(volume_mult, 3),
        },
        "waterfall": [
            {"stage": "Baseline Profit", "value": round(base_net_profit, 2)},
            {"stage": "Revenue Effect", "value": round(proj_net_rev - base_net_rev, 2)},
            {"stage": "COGS Effect", "value": round(-(proj_cogs - base_cogs), 2)},
            {"stage": "OpEx & Shipping Effect", "value": round(-((proj_total_exp + proj_shipping) - (base_total_exp + base_shipping)), 2)},
            {"stage": "Projected Profit", "value": round(proj_net_profit, 2)},
        ],
    }
