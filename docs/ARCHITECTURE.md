# RevenueIQ System Architecture & Entity Relationship Diagram

## Normalized Database Schema (23 Entities)

```mermaid
erDiagram
    WORKSPACES ||--o{ WORKSPACE_MEMBERS : has
    USERS ||--o{ WORKSPACE_MEMBERS : joins
    WORKSPACES ||--o{ DATASETS : owns
    DATASETS ||--o{ IMPORT_JOBS : tracks
    DATASETS ||--o{ CATEGORIES : organizes
    DATASETS ||--o{ CUSTOMERS : contains
    DATASETS ||--o{ PRODUCTS : contains
    DATASETS ||--o{ ORDERS : records
    DATASETS ||--o{ EXPENSES : records
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--o{ ORDER_ITEMS : includes
    PRODUCTS ||--o{ ORDER_ITEMS : sold_as
    ORDERS ||--o{ PAYMENTS : settled_by
    ORDERS ||--o{ REFUNDS : reversed_by
    DATASETS ||--o{ FORECAST_RUNS : generates
    FORECAST_RUNS ||--o{ FORECAST_RESULTS : outputs
    DATASETS ||--o{ ANOMALIES : detects
    DATASETS ||--o{ LEAKAGE_FINDINGS : flags
    DATASETS ||--o{ RECOMMENDATIONS : suggests
    DATASETS ||--o{ SAVED_SCENARIOS : models
    WORKSPACES ||--o{ REPORTS : exports
    WORKSPACES ||--o{ NOTIFICATIONS : alerts
    WORKSPACES ||--o{ AUDIT_LOGS : audits
```

## Key Architectural Principles

1. **Workspace Isolation:** Every table includes `workspace_id` indexed and filtered in every SQLAlchemy query using the authenticated `CurrentContext`.
2. **Database Portability:** Runs seamlessly on PostgreSQL 16 (Docker/Supabase) and SQLite locally (zero setup) via dialect-safe SQLAlchemy 2.0 column definitions.
3. **Zero Silent Data Loss:** Uploaded CSV/XLSX/JSON files report exact counts of missing values, duplicate rows, and invalid records without silent modification.
4. **No Data Leakage in ML:** Forecasting always evaluates models on a strict chronological holdout tail before refitting the lowest-WAPE winner on the full series.
