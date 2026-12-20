from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sqlalchemy.orm import Session

from app.models.entities import Customer, Dataset
from app.services.analytics_service import load_orders_df


def _assign_rfm_segment(r_score: int, f_score: int, m_score: int) -> str:
    if r_score >= 4 and f_score >= 4 and m_score >= 4:
        return "Champions"
    if f_score >= 4 and m_score >= 3:
        return "Loyal Customers"
    if m_score >= 4 and r_score >= 3:
        return "High-Value Customers"
    if r_score >= 4 and f_score <= 2:
        return "New Customers"
    if r_score >= 3 and f_score >= 2:
        return "Potential Loyalists"
    if r_score <= 2 and (f_score >= 3 or m_score >= 3):
        return "At-Risk Customers"
    return "Inactive Customers"


def get_customer_intelligence(db: Session, workspace_id: str, dataset: Dataset) -> Dict[str, Any]:
    df = load_orders_df(db, workspace_id, dataset.id)
    customers = db.query(Customer).filter(Customer.workspace_id == workspace_id, Customer.dataset_id == dataset.id).all()
    if df.empty or not customers:
        return {"empty": True, "summary": {}, "segments": [], "customers": [], "cohorts": []}

    cust_lookup = {c.id: c for c in customers}
    ref_date = df["order_date"].max() + pd.Timedelta(days=1)

    rfm = df.groupby("customer_id").agg(
        last_order=("order_date", "max"),
        first_order=("order_date", "min"),
        frequency=("id", "count"),
        monetary=("net_revenue", "sum"),
        avg_order=("net_revenue", "mean"),
        refunds=("refund_amount", "sum"),
    ).reset_index()

    rfm["recency_days"] = (ref_date - rfm["last_order"]).dt.days.astype(int)
    rfm["tenure_days"] = np.maximum(1, (ref_date - rfm["first_order"]).dt.days.astype(int))

    # Quantile scoring 1..5
    def _qscore(series: pd.Series, reverse: bool = False) -> pd.Series:
        ranks = series.rank(method="first", pct=True)
        scores = np.ceil(ranks * 5).clip(1, 5).astype(int)
        return (6 - scores) if reverse else scores

    rfm["r_score"] = _qscore(rfm["recency_days"], reverse=True)
    rfm["f_score"] = _qscore(rfm["frequency"], reverse=False)
    rfm["m_score"] = _qscore(rfm["monetary"], reverse=False)
    rfm["segment"] = [
        _assign_rfm_segment(int(r), int(f), int(m))
        for r, f, m in zip(rfm["r_score"], rfm["f_score"], rfm["m_score"])
    ]

    # Real K-Means clustering (up to 4 clusters if sufficient customers)
    n_clusters = min(4, max(2, len(rfm) // 10))
    if len(rfm) >= 6:
        features = rfm[["recency_days", "frequency", "monetary"]].fillna(0.0).values
        scaled = StandardScaler().fit_transform(features)
        km = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        rfm["cluster_id"] = km.fit_predict(scaled)
        # Order clusters by mean monetary value so labels are meaningful
        cluster_means = rfm.groupby("cluster_id")["monetary"].mean().sort_values(ascending=False).index.tolist()
        cluster_names = ["Tier 1 — Core Value", "Tier 2 — Growth Potential", "Tier 3 — Steady", "Tier 4 — Re-Engage"]
        c_label_map = {cid: cluster_names[idx] if idx < len(cluster_names) else f"Cluster {idx + 1}" for idx, cid in enumerate(cluster_means)}
        rfm["cluster_label"] = rfm["cluster_id"].map(c_label_map)
    else:
        rfm["cluster_id"] = 0
        rfm["cluster_label"] = "Single Cohort"

    # Estimated CLV (historical annualised run-rate * 2.5 expected active years * retention proxy)
    has_sufficient_history = (df["order_date"].max() - df["order_date"].min()).days >= 90
    rfm["annualized_value"] = rfm["monetary"] / np.maximum(rfm["tenure_days"] / 365.0, 0.25)
    rfm["churn_risk_score"] = np.clip(
        (rfm["recency_days"] / max(float(rfm["recency_days"].quantile(0.95)), 1.0)) * 75.0
        + np.where(rfm["frequency"] <= 1, 20.0, np.where(rfm["frequency"] <= 3, 10.0, 0.0)),
        4.0,
        98.0,
    ).round(1)
    rfm["clv"] = (rfm["annualized_value"] * (1.0 - (rfm["churn_risk_score"] / 220.0)) * 2.2).round(2)

    total_rev = float(rfm["monetary"].sum())
    repeat_rate = round(float((rfm["frequency"] >= 2).mean() * 100.0), 2)
    retention_rate = round(float((rfm["recency_days"] <= 90).mean() * 100.0), 2)
    avg_clv = round(float(rfm["clv"].mean()), 2)
    avg_spend = round(float(rfm["monetary"].mean()), 2)
    avg_freq = round(float(rfm["frequency"].mean()), 2)
    top_10_conc = round(float(rfm["monetary"].nlargest(10).sum() / max(total_rev, 1e-9) * 100.0), 2)

    seg_agg = rfm.groupby("segment").agg(
        count=("customer_id", "count"),
        revenue=("monetary", "sum"),
        avg_recency=("recency_days", "mean"),
        avg_frequency=("frequency", "mean"),
        avg_clv=("clv", "mean"),
    ).reset_index().sort_values("revenue", ascending=False)
    segments = [
        {
            "segment": r["segment"],
            "customers": int(r["count"]),
            "revenue": round(float(r["revenue"]), 2),
            "share_pct": round(float(r["revenue"]) / max(total_rev, 1e-9) * 100.0, 1),
            "avg_recency_days": round(float(r["avg_recency"]), 1),
            "avg_frequency": round(float(r["avg_frequency"]), 1),
            "avg_clv": round(float(r["avg_clv"]), 2),
        }
        for _, r in seg_agg.iterrows()
    ]

    # Cluster scatter data
    clusters = [
        {
            "customer_id": r["customer_id"],
            "name": cust_lookup[r["customer_id"]].name if r["customer_id"] in cust_lookup else "Customer",
            "recency_days": int(r["recency_days"]),
            "frequency": int(r["frequency"]),
            "monetary": round(float(r["monetary"]), 2),
            "cluster": r["cluster_label"],
            "segment": r["segment"],
        }
        for _, r in rfm.head(180).iterrows()
    ]

    # Cohort retention heatmap (last 8 cohorts, up to 6 months forward)
    df["order_month"] = df["order_date"].dt.to_period("M")
    first_m = df.groupby("customer_id")["order_month"].min().rename("cohort_month")
    df_c = df.merge(first_m, on="customer_id")
    df_c["cohort_index"] = (df_c["order_month"].dt.year - df_c["cohort_month"].dt.year) * 12 + (df_c["order_month"].dt.month - df_c["cohort_month"].dt.month)
    c_table = df_c.groupby(["cohort_month", "cohort_index"])["customer_id"].nunique().unstack(fill_value=0)
    cohorts = []
    if not c_table.empty:
        recent_cohorts = c_table.sort_index().tail(8)
        for cohort_m, row in recent_cohorts.iterrows():
            base = float(row.get(0, 0))
            if base <= 0:
                continue
            periods = []
            for idx in range(0, 6):
                if idx in row.index:
                    periods.append(round(float(row[idx]) / base * 100.0, 1))
                else:
                    periods.append(None)
            cohorts.append({"cohort": str(cohort_m), "size": int(base), "retention": periods})

    # Acquisition trend
    acq = first_m.value_counts().sort_index().tail(12)
    acquisition_trend = [{"month": str(k), "new_customers": int(v)} for k, v in acq.items()]

    # Customer directory (top 120 sorted by revenue)
    rfm_sorted = rfm.sort_values("monetary", ascending=False)
    customer_rows = []
    for _, r in rfm_sorted.head(120).iterrows():
        c = cust_lookup.get(r["customer_id"])
        customer_rows.append({
            "customer_id": r["customer_id"],
            "external_id": c.external_id if c else r["customer_id"][:8],
            "name": c.name if c else "Enterprise Customer",
            "email": c.email if c else "",
            "region": c.region if c else "Unknown",
            "country": c.country if c else "",
            "tier": c.segment_tier if c else "Mid-Market",
            "recency_days": int(r["recency_days"]),
            "frequency": int(r["frequency"]),
            "monetary": round(float(r["monetary"]), 2),
            "avg_order": round(float(r["avg_order"]), 2),
            "rfm_score": f"{int(r['r_score'])}{int(r['f_score'])}{int(r['m_score'])}",
            "segment": r["segment"],
            "cluster": r["cluster_label"],
            "clv": round(float(r["clv"]), 2),
            "churn_risk_score": float(r["churn_risk_score"]),
            "last_order_date": r["last_order"].strftime("%Y-%m-%d"),
        })

    return {
        "empty": False,
        "has_churn_history": has_sufficient_history,
        "summary": {
            "total_customers": int(len(rfm)),
            "repeat_purchase_rate_pct": repeat_rate,
            "retention_rate_pct": retention_rate,
            "avg_clv": avg_clv,
            "avg_customer_spend": avg_spend,
            "avg_purchase_frequency": avg_freq,
            "top_10_concentration_pct": top_10_conc,
            "at_risk_count": int((rfm["segment"] == "At-Risk Customers").sum()),
            "champions_count": int((rfm["segment"] == "Champions").sum()),
        },
        "segments": segments,
        "clusters": clusters,
        "cohorts": cohorts,
        "acquisition_trend": acquisition_trend,
        "customers": customer_rows,
        "methodology": "Segments are derived from quantile-binned RFM (Recency, Frequency, Monetary) scores (1–5 each) alongside K-Means clustering on standardized RFM vectors. Churn risk combines recency percentile with purchase frequency; CLV uses tenure-adjusted annualized value weighted by retention.",
    }
