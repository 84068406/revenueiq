from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
from sqlalchemy.orm import Session

from app.models.entities import Dataset, LeakageFinding, Order, Payment


def run_leakage_scan(db: Session, workspace_id: str, dataset_id: str) -> Dict[str, Any]:
    """Scan orders and payments for revenue leakage. Preserves already-resolved statuses on re-scan."""
    existing_resolved = {
        (f.external_order_id, f.category)
        for f in db.query(LeakageFinding)
        .filter(
            LeakageFinding.workspace_id == workspace_id,
            LeakageFinding.dataset_id == dataset_id,
            LeakageFinding.status == "resolved",
        )
        .all()
    }
    db.query(LeakageFinding).filter(
        LeakageFinding.workspace_id == workspace_id,
        LeakageFinding.dataset_id == dataset_id,
        LeakageFinding.status != "resolved",
    ).delete()

    orders = db.query(Order).filter(Order.workspace_id == workspace_id, Order.dataset_id == dataset_id).all()
    if not orders:
        db.commit()
        return {"created": 0}

    ship_vals = [float(o.shipping_cost or 0.0) for o in orders if (o.shipping_cost or 0) > 0]
    ship_p98 = float(np.percentile(ship_vals, 98)) if len(ship_vals) >= 10 else 350.0
    ship_median = float(np.median(ship_vals)) if ship_vals else 50.0

    payments_by_order: Dict[str, Payment] = {
        p.order_id: p
        for p in db.query(Payment).filter(Payment.workspace_id == workspace_id, Payment.dataset_id == dataset_id).all()
    }

    findings: List[LeakageFinding] = []

    def _add(order: Order, cat: str, sev: str, conf: str, amt: float, evidence: str, action: str) -> None:
        if (order.external_order_id, cat) in existing_resolved:
            return
        findings.append(
            LeakageFinding(
                workspace_id=workspace_id,
                dataset_id=dataset_id,
                order_id=order.id,
                external_order_id=order.external_order_id,
                category=cat,
                severity=sev,
                confidence_type=conf,
                estimated_amount=round(max(0.0, amt), 2),
                detection_date=order.order_date,
                evidence=evidence,
                recommended_action=action,
                status="open",
            )
        )

    # Duplicate signature check
    seen_sig: Dict[tuple, Order] = {}
    for o in orders:
        gross = float(o.gross_amount or 0.0)
        disc = float(o.discount_amount or 0.0)
        refund = float(o.refund_amount or 0.0)
        ship = float(o.shipping_cost or 0.0)
        net_rev = float(o.net_revenue or 0.0)
        cogs = None if o.cogs_amount is None else float(o.cogs_amount)

        # 1. Duplicate transactions
        sig = (o.customer_id, o.order_date, round(gross, 2))
        if o.is_duplicate_flag or sig in seen_sig:
            _add(
                o,
                "Duplicate Transaction",
                "high",
                "suspected" if not o.is_duplicate_flag else "confirmed",
                net_rev,
                f"Order matches customer, date ({o.order_date}), and gross value (${gross:,.2f}) of another transaction.",
                "Verify billing ledger, void duplicate invoice if confirmed, and issue reconciliation memo.",
            )
        else:
            seen_sig[sig] = o

        # 2. Excessive discount (>30% of gross)
        if gross > 0 and (disc / gross) > 0.30:
            pct = (disc / gross) * 100.0
            excess = disc - (gross * 0.15)
            _add(
                o,
                "Excessive Discount",
                "high" if pct >= 40 else "medium",
                "suspected",
                excess,
                f"Discount of ${disc:,.2f} represents {pct:.1f}% of gross order value (benchmark cap: 15%).",
                "Audit deal-desk approval trail and enforce discount guardrails in quoting workflow.",
            )

        # 3. Payment discrepancy / missing payment
        pay = payments_by_order.get(o.id)
        if o.status == "completed":
            expected = float(pay.expected_amount) if pay else (gross - disc + float(o.tax_amount or 0.0))
            paid = float(o.payment_amount or 0.0)
            if o.payment_status == "unpaid" or (expected > 0 and paid == 0):
                _add(
                    o,
                    "Missing Payment",
                    "critical",
                    "confirmed",
                    expected,
                    f"Completed order expects ${expected:,.2f} payment but recorded $0.00 settled.",
                    "Escalate immediately to Accounts Receivable and confirm payment gateway settlement.",
                )
            elif expected > 0 and (expected - paid) > max(25.0, expected * 0.03):
                _add(
                    o,
                    "Payment Discrepancy",
                    "high",
                    "confirmed",
                    expected - paid,
                    f"Collected ${paid:,.2f} against expected ${expected:,.2f} (shortfall: ${expected - paid:,.2f}).",
                    "Reconcile invoice against bank settlement for partial wire, FX fee, or withholding mismatch.",
                )

        # 4. Abnormal refund (full refund or >60% on large order)
        if refund > 0 and gross > 0 and (refund / max(gross - disc, 1.0)) >= 0.90 and net_rev == 0 and (gross - disc) >= 6000:
            _add(
                o,
                "Abnormal Refund",
                "medium",
                "suspected",
                refund,
                f"Full refund of ${refund:,.2f} issued on high-value order (${gross - disc:,.2f} net billed).",
                "Review customer support ticket and contract SLA clauses for root cause.",
            )

        # 5. Negative-margin sale
        if cogs is not None and o.status == "completed" and (net_rev - cogs) < 0:
            loss = cogs - net_rev
            _add(
                o,
                "Negative-Margin Sale",
                "high",
                "confirmed",
                loss,
                f"Order net revenue (${net_rev:,.2f}) fell below direct COGS (${cogs:,.2f}), yielding -${loss:,.2f} gross loss.",
                "Reprice SKU floor or block discounts below unit cost plus minimum margin threshold.",
            )

        # 6. Unusual shipping cost
        if ship > max(ship_p98, ship_median * 5.0) and ship > 350.0:
            _add(
                o,
                "Unusual Shipping Cost",
                "low",
                "suspected",
                ship - ship_median,
                f"Shipping cost of ${ship:,.2f} is significantly above dataset median (${ship_median:,.2f}).",
                "Check carrier surcharge, expedited freight billing, or duplicate shipping label.",
            )

    if findings:
        db.add_all(findings)
    db.commit()
    return {"created": len(findings)}


def get_leakage_report(db: Session, workspace_id: str, dataset: Dataset) -> Dict[str, Any]:
    rows = (
        db.query(LeakageFinding)
        .filter(LeakageFinding.workspace_id == workspace_id, LeakageFinding.dataset_id == dataset.id)
        .order_by(LeakageFinding.estimated_amount.desc())
        .all()
    )
    orders_gross = sum(
        float(o[0] or 0.0)
        for o in db.query(Order.gross_amount).filter(Order.workspace_id == workspace_id, Order.dataset_id == dataset.id).all()
    )

    open_rows = [r for r in rows if r.status != "resolved"]
    total_amt = sum(float(r.estimated_amount or 0.0) for r in open_rows)
    confirmed_amt = sum(float(r.estimated_amount or 0.0) for r in open_rows if r.confidence_type == "confirmed")
    suspected_amt = sum(float(r.estimated_amount or 0.0) for r in open_rows if r.confidence_type != "confirmed")

    by_cat: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        entry = by_cat.setdefault(r.category, {"category": r.category, "count": 0, "amount": 0.0, "confirmed": 0, "suspected": 0})
        entry["count"] += 1
        if r.status != "resolved":
            entry["amount"] = round(entry["amount"] + float(r.estimated_amount or 0.0), 2)
        if r.confidence_type == "confirmed":
            entry["confirmed"] += 1
        else:
            entry["suspected"] += 1

    items = [
        {
            "id": r.id,
            "order_id": r.order_id,
            "external_order_id": r.external_order_id,
            "category": r.category,
            "severity": r.severity,
            "confidence_type": r.confidence_type,
            "estimated_amount": round(float(r.estimated_amount or 0.0), 2),
            "detection_date": r.detection_date.isoformat() if r.detection_date else None,
            "evidence": r.evidence,
            "recommended_action": r.recommended_action,
            "status": r.status,
        }
        for r in rows[:200]
    ]

    return {
        "summary": {
            "total_open_amount": round(total_amt, 2),
            "confirmed_amount": round(confirmed_amt, 2),
            "suspected_amount": round(suspected_amt, 2),
            "leakage_pct": round((total_amt / max(orders_gross, 1e-9)) * 100.0, 2),
            "total_findings": len(rows),
            "open_findings": len(open_rows),
            "resolved_findings": len(rows) - len(open_rows),
        },
        "by_category": sorted(by_cat.values(), key=lambda x: x["amount"], reverse=True),
        "findings": items,
    }
