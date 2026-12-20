# RevenueIQ — Enterprise Business Intelligence Platform

> **Transform Data. Discover Intelligence. Drive Growth.**

RevenueIQ is a full-stack, production-oriented enterprise revenue intelligence platform built with **Next.js 15 (App Router, TypeScript)**, **Tailwind CSS**, **Framer Motion**, **FastAPI**, **SQLAlchemy 2.0**, **PostgreSQL**, **Scikit-learn**, **XGBoost**, and **Statsmodels**.

---

## Executive Overview

Organizations often store revenue, expense, customer, and fulfillment data across disconnected spreadsheets and billing exports — making it difficult to detect margin compression, duplicate invoices, churn risk, and seasonal revenue trends.

**RevenueIQ** unifies raw CSV/XLSX/JSON business data into a single glassmorphism enterprise SaaS platform delivering:

- **Executive Overview Dashboard** — 12 live KPIs, Revenue vs Expenses, YoY comparison, category/region breakdown, business health indicators, forecast summary, and automated insights.
- **27 Functional Modules** across Workspace, Intelligence, Predictive Analytics, Data Management, and Administration.
- **RFM + K-Means Customer Intelligence** — Quantile RFM segmentation, standardized K-Means clustering, CLV estimation, cohort retention heatmap, and churn risk scoring.
- **Revenue Leakage & Anomaly Detection** — Confirmed discrepancies vs suspected anomalies (duplicates, excessive discounts, missing payments, negative-margin sales, unusual shipping) plus Isolation Forest, Z-Score, and IQR statistical anomaly scanning.
- **Multi-Model ML Forecasting** — Chronological train/test holdout pipeline comparing Seasonal Naive, Ridge Regression, Random Forest, XGBoost, and SARIMA with automatic WAPE-based model selection and 80% prediction intervals across 7d, 30d, 90d, 6m, and 12m horizons.
- **Interactive Business Simulator** — Real-time annualized what-if engine across 10 business levers with an explicit optional price-elasticity model and side-by-side scenario comparison.
- **Enterprise Reports & Security** — Audit-ready PDF (ReportLab), Excel (OpenPyXL), and formula-injection-safe CSV exports, bcrypt + JWT auth, server-enforced RBAC (`admin`, `manager`, `analyst`, `viewer`), workspace isolation, and immutable audit logs.

---

## Architecture

```mermaid
flowchart LR
    U["Browser / PWA (Desktop & Mobile)"] --> FE["Next.js 15 + React 19 + TS"]
    FE -->|"REST JSON + JWT / HTTP-Only Cookie"| API["FastAPI Backend (/api/v1)"]
    API --> SVC["Analytics, ML & Audit Services"]
    SVC --> DB[("PostgreSQL / SQLite Local")]
    SVC --> ML["Scikit-learn · XGBoost · SARIMA"]
    SVC --> REP["ReportLab PDF · OpenPyXL XLSX · CSV"]
```

---

## Quick Start (Local Development)

### 1. Backend (FastAPI)

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

- API Swagger Docs: `http://localhost:8000/docs`
- Health Check: `http://localhost:8000/health`
- First startup automatically initializes the database and seeds the clearly labelled **Demo Enterprise Dataset** (18 months of realistic orders, payments, refunds, expenses, customers, products, and injected leakage/anomaly patterns).

### 2. Frontend (Next.js)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000` and click **Explore Live Demo Workspace**.

### 3. Docker Compose (PostgreSQL + Redis + Full Stack)

```bash
docker compose up --build
```

---

## Demo Accounts

| Role | Email | Password |
|---|---|---|
| Administrator | `demo@revenueiq.app` | `RevenueIQ#Demo2026` |
| Business Manager | `manager@revenueiq.app` | `RevenueIQ#Manager2026` |
| Data Analyst | `analyst@revenueiq.app` | `RevenueIQ#Analyst2026` |
| Viewer | `viewer@revenueiq.app` | `RevenueIQ#Viewer2026` |

---

## Financial Metric Definitions

- **Net Revenue** = Gross Sales − Discounts − Refunds (excluding Tax)
- **Gross Profit** = Net Revenue − Cost of Goods Sold (COGS)
- **Net Profit** = Gross Profit − Operating Expenses − Shipping Costs
- **Break-Even Revenue** = Fixed Operating Costs ÷ Contribution Margin Ratio

> Missing cost or expense data is never fabricated — affected profitability metrics explicitly display as `Unavailable`.

---

## Testing

```bash
# Backend pytest suite (13 integration, ML, RBAC, isolation & report tests)
cd backend
pytest -v tests/test_revenueiq.py

# Frontend checks
cd frontend
npm run typecheck
npm run lint
npm run build
```

---

## Security Controls

- `bcrypt` password hashing (12 rounds) and signed HS256 JWT tokens with HTTP-only `SameSite=Lax` cookie support
- Server-enforced RBAC across all mutating and administrative endpoints
- Strict workspace-level and dataset-level SQL query isolation
- OWASP CSV/Excel formula injection neutralization on all exports
- Upload extension allowlist, filename sanitization, and 25 MB size enforcement
- Security headers middleware (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`)
- In-memory authentication rate limiting and immutable audit logging

---

## Deployment Blueprint

- **Frontend:** Vercel (`frontend/` root directory, set `NEXT_PUBLIC_API_URL`)
- **Backend:** Render / Railway / Fly.io (`backend/Dockerfile`, set `DATABASE_URL`, `REVENUEIQ_SECRET_KEY`, `CORS_ORIGINS`)
- **Database:** Supabase PostgreSQL (`postgresql+psycopg://...`)

---

## Documentation Index

- [Architecture & ER Diagram](docs/ARCHITECTURE.md)
- [Data Dictionary](docs/DATA_DICTIONARY.md)
- [Demo & Interview Guide](docs/INTERVIEW_GUIDE.md)

---

*Designed & Developed by Shubham Pathak*
