from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sqlalchemy.orm import Session

from app.models.entities import Anomaly, Dataset
from app.services.analytics_service import load_expenses_df, load_orders_df


def run_anomaly_scan(db: Session, workspace_id: str, dataset_id: str) -> Dict[str, Any]:
    """Run statistical (Z-score, IQR) and ML (Isolation Forest) anomaly detection on daily revenue, volume, and expenses."""
    existing_resolved = {
        (a.detection_date, a.domain, a.method)
        for a in db.query(Anomaly)
        .filter(Anomaly.workspace_id == workspace_id, Anomaly.dataset_id == dataset_id, Anomaly.status.in_(["reviewed", "resolved"]))
        .all()
    }
    db.query(Anomaly).filter(
        Anomaly.workspace_id == workspace_id,
        Anomaly.dataset_id == dataset_id,
        Anomaly.status == "open",
    ).delete()

    df = load_orders_df(db, workspace_id, dataset_id)
    exp_df = load_expenses_df(db, workspace_id, dataset_id)
    if df.empty:
        db.commit()
        return {"created": 0}

    found: List[Anomaly] = []

    def _add(dt, domain: str, method: str, sev: str, val: float, exp_val: float, ref: str, title: str, expl: str) -> None:
        if (dt, domain, method) in existing_resolved:
            return
        dev_pct = ((val - exp_val) / max(abs(exp_val), 1.0)) * 100.0
        found.append(
            Anomaly(
                workspace_id=workspace_id,
                dataset_id=dataset_id,
                detection_date=dt,
                domain=domain,
                method=method,
                severity=sev,
                metric_value=round(float(val), 2),
                expected_value=round(float(exp_val), 2),
                deviation_pct=round(float(dev_pct), 1),
                affected_reference=ref,
                title=title,
                explanation=expl,
                status="open",
            )
        )

    daily = df.groupby("order_date").agg(
        revenue=("net_revenue", "sum"),
        orders=("id", "count"),
        discounts=("discount_amount", "sum"),
        refunds=("refund_amount", "sum"),
        margin=("cogs_amount", lambda s: float(s.fillna(0.0).sum())),
    ).reset_index().sort_values("order_date")

    if len(daily) >= 20:
        # 1. Z-Score on daily revenue
        mean_rev = float(daily["revenue"].mean())
        std_rev = float(daily["revenue"].std())
        if std_rev > 1e-6:
            daily["z_rev"] = (daily["revenue"] - mean_rev) / std_rev
            for _, r in daily[daily["z_rev"].abs() >= 2.7].tail(10).iterrows():
                z = float(r["z_rev"])
                sev = "critical" if abs(z) >= 3.8 else ("high" if abs(z) >= 3.1 else "medium")
                kind = "spike" if z > 0 else "drop"
                _add(
                    r["order_date"].date(),
                    "revenue",
                    "Z-Score",
                    sev,
                    float(r["revenue"]),
                    mean_rev,
                    r["order_date"].strftime("%Y-%m-%d"),
                    f"Daily revenue {kind} detected (z={z:.2f})",
                    f"Daily revenue was ${r['revenue']:,.0f} vs baseline mean ${mean_rev:,.0f}. Statistical deviation does not imply fraud; verify promotions, seasonality, or large enterprise closes.",
                )

        # 2. Isolation Forest multivariate daily scan
        feats = daily[["revenue", "orders", "discounts", "refunds"]].fillna(0.0).values
        iso = IsolationForest(contamination=0.03, random_state=42)
        preds = iso.fit_predict(feats)
        daily["iso"] = preds
        med_rev = float(daily["revenue"].median())
        for _, r in daily[daily["iso"] == -1].tail(8).iterrows():
            _add(
                r["order_date"].date(),
                "volume" if r["orders"] > daily["orders"].quantile(0.95) else "transactions",
                "Isolation Forest",
                "medium" if float(r["revenue"]) < mean_rev * 2.5 else "high",
                float(r["revenue"]),
                med_rev,
                r["order_date"].strftime("%Y-%m-%d"),
                f"Multivariate outlier day ({int(r['orders'])} orders)",
                f"Joint pattern of revenue (${r['revenue']:,.0f}), orders ({int(r['orders'])}), discounts (${r['discounts']:,.0f}), and refunds (${r['refunds']:,.0f}) deviated from normal daily distribution.",
            )

        # 3. IQR scan on daily refunds
        ref_nonzero = daily[daily["refunds"] > 0]["refunds"]
        if len(ref_nonzero) >= 10:
            q1, q3 = float(ref_nonzero.quantile(0.25)), float(ref_nonzero.quantile(0.75))
            upper = q3 + 2.2 * (q3 - q1)
            for _, r in daily[daily["refunds"] > upper].tail(6).iterrows():
                _add(
                    r["order_date"].date(),
                    "refunds",
                    "IQR",
                    "medium",
                    float(r["refunds"]),
                    float(ref_nonzero.median()),
                    r["order_date"].strftime("%Y-%m-%d"),
                    "Elevated daily refund volume",
                    f"Refunds reached ${r['refunds']:,.0f}, exceeding the IQR upper fence (${upper:,.0f}). Inspect affected invoices and return reasons.",
                )

    # 4. Expense Z-Score by category
    if not exp_df.empty and len(exp_df) >= 12:
        for cat, grp in exp_df.groupby("category"):
            if len(grp) < 6:
                continue
            mu = float(grp["amount"].mean())
            sd = float(grp["amount"].std())
            if sd < 1e-6:
                continue
            for _, r in grp.iterrows():
                z = (float(r["amount"]) - mu) / sd
                if z >= 2.3:
                    _add(
                        r["expense_date"].date(),
                        "expenses",
                        "Z-Score",
                        "high" if z >= 3.0 else "medium",
                        float(r["amount"]),
                        mu,
                        str(cat),
                        f"Unusual {cat} expense spike",
                        f"Recorded ${r['amount']:,.0f} vs category average ${mu:,.0f} ({z:.1f}σ above mean). Confirm whether one-off campaign or billing error.",
                    )

    if found:
        db.add_all(found)
    db.commit()
    return {"created": len(found)}


def get_anomalies_report(db: Session, workspace_id: str, dataset: Dataset) -> Dict[str, Any]:
    rows = (
        db.query(Anomaly)
        .filter(Anomaly.workspace_id == workspace_id, Anomaly.dataset_id == dataset.id)
        .order_by(Anomaly.detection_date.desc())
        .all()
    )
    by_domain: Dict[str, int] = {}
    by_sev: Dict[str, int] = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    by_method: Dict[str, int] = {}
    for r in rows:
        by_domain[r.domain] = by_domain.get(r.domain, 0) + 1
        by_sev[r.severity] = by_sev.get(r.severity, 0) + 1
        by_method[r.method] = by_method.get(r.method, 0) + 1

    return {
        "summary": {
            "total": len(rows),
            "open": sum(1 for r in rows if r.status == "open"),
            "reviewed": sum(1 for r in rows if r.status == "reviewed"),
            "resolved": sum(1 for r in rows if r.status == "resolved"),
            "critical": by_sev.get("critical", 0),
            "high": by_sev.get("high", 0),
        },
        "by_domain": [{"domain": k, "count": v} for k, v in by_domain.items()],
        "by_method": [{"method": k, "count": v} for k, v in by_method.items()],
        "anomalies": [
            {
                "id": r.id,
                "detection_date": r.detection_date.isoformat(),
                "domain": r.domain,
                "method": r.method,
                "severity": r.severity,
                "metric_value": round(float(r.metric_value), 2),
                "expected_value": round(float(r.expected_value), 2),
                "deviation_pct": round(float(r.deviation_pct), 1),
                "affected_reference": r.affected_reference,
                "title": r.title,
                "explanation": r.explanation,
                "status": r.status,
            }
            for r in rows
        ],
        "disclaimer": "Statistical and ML anomalies indicate unusual patterns worth reviewing; they do not represent confirmed fraud.",
    }
