from __future__ import annotations

from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.models.entities import Dataset, Recommendation
from app.services.analytics_service import (
    get_expense_intelligence,
    get_product_intelligence,
    get_regional_intelligence,
    get_revenue_analytics,
)
from app.services.customer_service import get_customer_intelligence
from app.services.leakage_service import get_leakage_report


def generate_recommendations(db: Session, workspace_id: str, dataset_id: str) -> Dict[str, Any]:
    """Deterministic rule-based recommendation engine backed strictly by calculated metrics."""
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.workspace_id == workspace_id).first()
    if not ds:
        return {"created": 0}

    existing_status = {
        r.rec_key: r.status
        for r in db.query(Recommendation).filter(Recommendation.workspace_id == workspace_id, Recommendation.dataset_id == dataset_id).all()
    }
    db.query(Recommendation).filter(Recommendation.workspace_id == workspace_id, Recommendation.dataset_id == dataset_id).delete()

    recs: List[Recommendation] = []

    def _add(key: str, title: str, cat: str, prio: str, conf: str, impact: float, sup: dict, expl: str, action: str) -> None:
        recs.append(
            Recommendation(
                workspace_id=workspace_id,
                dataset_id=dataset_id,
                rec_key=key,
                title=title,
                category=cat,
                priority=prio,
                confidence=conf,
                estimated_impact=round(max(0.0, impact), 2),
                supporting_data=sup,
                explanation=expl,
                suggested_action=action,
                status=existing_status.get(key, "active"),
            )
        )

    # 1. Product margin recommendations
    prod_data = get_product_intelligence(db, workspace_id, ds)
    if not prod_data.get("empty") and prod_data.get("has_cost_data"):
        for p in prod_data["products"]:
            if p["margin_pct"] is not None and p["margin_pct"] < 18.0 and p["revenue"] > 10000:
                target_gain = p["revenue"] * (0.25 - p["margin_pct"] / 100.0)
                _add(
                    f"low_margin_{p['product_id']}",
                    f"Reprice High-Revenue Low-Margin SKU: {p['name']}",
                    "Profitability",
                    "critical" if p["margin_pct"] < 8 else "high",
                    "High",
                    max(0.0, target_gain),
                    {"revenue": p["revenue"], "margin_pct": p["margin_pct"], "units": p["units"]},
                    f"{p['name']} generated ${p['revenue']:,.0f} in revenue across {p['units']:,} units but returned only {p['margin_pct']}% gross margin.",
                    "Negotiate supplier/unit cost reduction or adjust list price upward by 6–10% to restore healthy gross margin.",
                )
                break

        high_return = sorted(prod_data["products"], key=lambda x: x["return_rate_pct"], reverse=True)
        if high_return and high_return[0]["return_rate_pct"] >= 5.5:
            hp = high_return[0]
            _add(
                f"high_return_{hp['product_id']}",
                f"Reduce Refund Rate on {hp['name']}",
                "Product Quality",
                "high",
                "High",
                hp["revenue"] * (hp["return_rate_pct"] / 100.0) * 0.5,
                {"return_rate_pct": hp["return_rate_pct"], "revenue": hp["revenue"], "orders": hp["orders"]},
                f"{hp['name']} experiences a {hp['return_rate_pct']}% refund/return rate, materially above healthy SaaS/enterprise benchmarks (<3.5%).",
                "Audit root return reasons, tighten onboarding QA, and review warranty/SLA commitments for this SKU.",
            )

    # 2. Revenue leakage remediation
    leak = get_leakage_report(db, workspace_id, ds)
    ls = leak["summary"]
    if ls["total_open_amount"] > 0:
        _add(
            "leakage_recovery",
            f"Recover ${ls['total_open_amount']:,.0f} in Open Revenue Leakage",
            "Revenue Integrity",
            "critical" if ls["leakage_pct"] >= 2.5 else "high",
            "High",
            ls["total_open_amount"] * 0.65,
            {"open_amount": ls["total_open_amount"], "confirmed_amount": ls["confirmed_amount"], "open_findings": ls["open_findings"]},
            f"{ls['open_findings']} unresolved leakage findings represent {ls['leakage_pct']}% of gross sales, including ${ls['confirmed_amount']:,.0f} confirmed discrepancies.",
            "Assign Accounts Receivable and Deal Desk to clear missing payments, duplicate invoices, and >30% discount overrides first.",
        )

    # 3. Customer churn risk
    cust = get_customer_intelligence(db, workspace_id, ds)
    if not cust.get("empty"):
        at_risk = [c for c in cust["customers"] if c["segment"] == "At-Risk Customers"]
        if at_risk:
            at_risk_rev = sum(c["monetary"] for c in at_risk)
            _add(
                "at_risk_retention",
                f"Launch Retention Playbook for {len(at_risk)} At-Risk Accounts",
                "Customer Retention",
                "high",
                "Medium-High",
                at_risk_rev * 0.28,
                {"at_risk_accounts": len(at_risk), "historical_revenue": round(at_risk_rev, 2)},
                f"{len(at_risk)} previously valuable accounts show elevated recency gaps and represent ${at_risk_rev:,.0f} in historical spend.",
                "Trigger executive business reviews (QBRs) and targeted renewal incentives before churn crystallizes.",
            )

        conc = cust["summary"]["top_10_concentration_pct"]
        if conc >= 16.0:
            _add(
                "customer_concentration",
                "Diversify Top-10 Customer Revenue Concentration",
                "Risk Management",
                "medium",
                "High",
                0.0,
                {"top_10_share_pct": conc},
                f"Your top 10 customers contribute {conc}% of total revenue, increasing revenue volatility if any flagship account churns.",
                "Accelerate mid-market acquisition and multi-year contract lock-ins across secondary customer cohorts.",
            )

    # 4. Excessive discount expenditure
    rev_data = get_revenue_analytics(db, workspace_id, ds, granularity="monthly")
    if not rev_data.get("empty"):
        disc = rev_data["summary"]["discounts"]
        gross = rev_data["summary"]["gross_sales"]
        if gross > 0 and (disc / gross) >= 0.06:
            _add(
                "discount_discipline",
                "Tighten Discount Governance to Expand Margin",
                "Pricing Strategy",
                "medium",
                "High",
                disc * 0.22,
                {"total_discounts": disc, "discount_pct": round((disc / gross) * 100.0, 2)},
                f"Discounts total ${disc:,.0f} ({(disc / gross) * 100.0:.1f}% of gross sales). Reducing discretionary discounting directly lifts net profit.",
                "Require VP approval for discounts above 15% and tie sales compensation to net realized margin.",
            )

    # 5. Operating expense variance
    exp_data = get_expense_intelligence(db, workspace_id, ds)
    if not exp_data.get("empty"):
        over_budget = [c for c in exp_data["by_category"] if c["variance_pct"] > 6.0]
        if over_budget:
            top_ob = sorted(over_budget, key=lambda x: x["variance_pct"], reverse=True)[0]
            _add(
                f"opex_over_{top_ob['category'].lower().replace(' ', '_')}",
                f"Audit {top_ob['category']} Spend Variance (+{top_ob['variance_pct']}% vs Budget)",
                "Cost Optimization",
                "medium",
                "High",
                max(0.0, top_ob["amount"] - top_ob["budget"]),
                {"actual": top_ob["amount"], "budget": top_ob["budget"], "variance_pct": top_ob["variance_pct"]},
                f"{top_ob['category']} expenditure exceeded budget by ${top_ob['amount'] - top_ob['budget']:,.0f} (+{top_ob['variance_pct']}%).",
                "Review vendor contracts, campaign ROI, and recurring commitments for reallocation opportunities.",
            )

    # 6. Regional opportunity
    reg_data = get_regional_intelligence(db, workspace_id, ds)
    if not reg_data.get("empty") and len(reg_data["regions"]) >= 3:
        bottom_reg = reg_data["regions"][-1]
        _add(
            f"region_growth_{bottom_reg['region'].lower().replace(' ', '_')}",
            f"Evaluate Expansion Potential in {bottom_reg['region']}",
            "Growth Strategy",
            "low",
            "Medium",
            bottom_reg["revenue"] * 0.30,
            {"region_revenue": bottom_reg["revenue"], "share_pct": bottom_reg["share_pct"], "customers": bottom_reg["customers"]},
            f"{bottom_reg['region']} currently represents {bottom_reg['share_pct']}% of revenue across {bottom_reg['customers']} active accounts.",
            "Test localized partner distribution or self-serve campaigns to diversify geographic growth.",
        )

    if recs:
        db.add_all(recs)
    db.commit()
    return {"created": len(recs)}


def list_recommendations(db: Session, workspace_id: str, dataset_id: str) -> List[Dict[str, Any]]:
    rows = (
        db.query(Recommendation)
        .filter(Recommendation.workspace_id == workspace_id, Recommendation.dataset_id == dataset_id)
        .order_by(Recommendation.estimated_impact.desc())
        .all()
    )
    prio_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    rows.sort(key=lambda r: (0 if r.status == "active" else 1, prio_rank.get(r.priority, 4), -float(r.estimated_impact)))
    return [
        {
            "id": r.id,
            "title": r.title,
            "category": r.category,
            "priority": r.priority,
            "confidence": r.confidence,
            "estimated_impact": round(float(r.estimated_impact), 2),
            "supporting_data": r.supporting_data,
            "explanation": r.explanation,
            "suggested_action": r.suggested_action,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
