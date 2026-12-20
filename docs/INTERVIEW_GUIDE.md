# RevenueIQ — Portfolio Demo & Interview Guide

## 3-Minute Demo Script

1. **Login (`/login`)**: Click **Explore Live Demo Workspace** to enter the isolated demo tenant with 18 months of seeded enterprise data.
2. **Executive Overview (`/overview`)**: Highlight the 12 animated KPIs, Revenue vs Expenses chart, Business Health Indicators, and switch filters (Region / 90D / Currency) to demonstrate live backend recalculation.
3. **Revenue Leakage (`/leakage`) & Anomalies (`/anomalies`)**: Show how confirmed billing discrepancies are separated from suspected anomalies, and how statistical outliers are explicitly distinguished from fraud.
4. **Customer Intelligence (`/customers`)**: Showcase real scikit-learn K-Means clustering, RFM segmentation, and the cohort retention heatmap.
5. **ML Forecasting (`/forecasting`)**: Switch horizon (30D → 90D), click **Retrain Pipeline**, and show the out-of-sample MAE/RMSE/WAPE/R² leaderboard comparing 5 models with zero future data leakage.
6. **Business Simulator (`/simulator`)**: Adjust Price +10%, toggle Demand Elasticity on/off to show transparent economic modeling, and save a custom scenario.
7. **Reports (`/reports`)**: Generate an Executive Summary PDF and Excel workbook and open the downloaded file.

## Resume-Ready Description

> **RevenueIQ — Enterprise Business Intelligence Platform** | *Next.js 15, TypeScript, Tailwind CSS, FastAPI, PostgreSQL, SQLAlchemy, Scikit-learn, XGBoost, Statsmodels, Docker*
> - Architected and deployed a 27-module enterprise revenue intelligence SaaS featuring glassmorphism dark/light themes, mobile-first PWA navigation, RBAC (`admin`/`manager`/`analyst`/`viewer`), and workspace-isolated PostgreSQL/SQLAlchemy APIs.
> - Built Python ML pipelines for multi-model time-series forecasting (Ridge, Random Forest, XGBoost, SARIMA with chronological holdout & WAPE auto-selection), Isolation Forest/Z-Score/IQR anomaly detection, and RFM + K-Means customer clustering.
> - Engineered formula-injection-safe PDF/XLSX/CSV report exports, automated revenue leakage auditing, and a real-time what-if business simulator backed by 13 passing automated pytest integration tests and GitHub Actions CI.
