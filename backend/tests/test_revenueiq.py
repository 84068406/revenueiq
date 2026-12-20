from __future__ import annotations

import io

import pytest
from fastapi.testclient import TestClient

from app.core.security import sanitize_spreadsheet_cell
from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def admin_headers(client: TestClient):
    res = client.post("/api/v1/auth/demo")
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_endpoint(client: TestClient):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"
    assert res.json()["database"] == "connected"


def test_unauthenticated_blocked(client: TestClient):
    res = client.get("/api/v1/dashboard/overview")
    assert res.status_code == 401


def test_demo_login_and_executive_overview(client: TestClient, admin_headers: dict):
    res = client.get("/api/v1/dashboard/overview", headers=admin_headers)
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["empty"] is False
    assert data["kpis"]["total_revenue"] > 0
    assert data["kpis"]["total_orders"] > 100
    assert data["kpis"]["gross_profit"] is not None
    assert data["dataset"]["is_demo"] is True
    assert len(data["monthly_series"]) >= 12


def test_filtered_dashboard_updates_metrics(client: TestClient, admin_headers: dict):
    full = client.get("/api/v1/dashboard/overview", headers=admin_headers).json()["kpis"]["total_revenue"]
    na = client.get("/api/v1/dashboard/overview?region=North%20America", headers=admin_headers).json()["kpis"]["total_revenue"]
    assert 0 < na < full


def test_revenue_profitability_expenses_sales_products_regions(client: TestClient, admin_headers: dict):
    for url in [
        "/api/v1/dashboard/performance",
        "/api/v1/revenue/analytics?granularity=monthly",
        "/api/v1/revenue/analytics?granularity=quarterly",
        "/api/v1/profitability/analytics",
        "/api/v1/expenses/analytics",
        "/api/v1/sales/analytics",
        "/api/v1/customers/intelligence",
        "/api/v1/products/intelligence",
        "/api/v1/regions/intelligence",
    ]:
        r = client.get(url, headers=admin_headers)
        assert r.status_code == 200, f"{url}: {r.text}"
        assert r.json().get("empty") is False


def test_leakage_anomalies_and_recommendations(client: TestClient, admin_headers: dict):
    lk = client.get("/api/v1/leakage", headers=admin_headers)
    assert lk.status_code == 200
    assert lk.json()["summary"]["total_findings"] > 0

    an = client.get("/api/v1/anomalies", headers=admin_headers)
    assert an.status_code == 200
    assert an.json()["summary"]["total"] > 0
    assert "not represent confirmed fraud" in an.json()["disclaimer"].lower()

    rec = client.get("/api/v1/recommendations", headers=admin_headers)
    assert rec.status_code == 200
    assert len(rec.json()) >= 3


def test_ml_forecasting_pipeline(client: TestClient, admin_headers: dict):
    res = client.post(
        "/api/v1/forecasting/train",
        json={"target": "revenue", "horizon_days": 30},
        headers=admin_headers,
    )
    assert res.status_code == 200, res.text
    fc = res.json()
    assert fc["selected_model"]
    assert len(fc["model_comparison"]) >= 4
    assert fc["summary"]["projected_total"] > 0
    assert fc["summary"]["upper_bound"] >= fc["summary"]["lower_bound"]


def test_simulator_and_elasticity_transparency(client: TestClient, admin_headers: dict):
    base = client.post("/api/v1/scenarios/simulate", json={}, headers=admin_headers).json()
    price_up_no_el = client.post(
        "/api/v1/scenarios/simulate",
        json={"price_change_pct": 10, "enable_elasticity": False},
        headers=admin_headers,
    ).json()
    price_up_el = client.post(
        "/api/v1/scenarios/simulate",
        json={"price_change_pct": 10, "enable_elasticity": True, "price_elasticity": -0.8},
        headers=admin_headers,
    ).json()
    assert price_up_no_el["impact"]["volume_multiplier"] == 1.0
    assert price_up_el["impact"]["volume_multiplier"] < 1.0
    assert price_up_no_el["projected"]["revenue"] > base["projected"]["revenue"]


def test_report_generation_csv_xlsx_pdf(client: TestClient, admin_headers: dict):
    for fmt in ("csv", "xlsx", "pdf"):
        r = client.post(
            "/api/v1/reports/generate",
            json={"report_type": "executive_summary", "file_format": fmt},
            headers=admin_headers,
        )
        assert r.status_code == 201, r.text
        rep_id = r.json()["id"]
        dl = client.get(f"/api/v1/reports/{rep_id}/download", headers=admin_headers)
        assert dl.status_code == 200
        assert len(dl.content) > 100


def test_transactions_pagination_and_csv_export(client: TestClient, admin_headers: dict):
    tx = client.get("/api/v1/transactions?page=1&page_size=10", headers=admin_headers)
    assert tx.status_code == 200
    assert len(tx.json()["items"]) == 10
    assert tx.json()["total"] > 100

    exp = client.get("/api/v1/transactions/export", headers=admin_headers)
    assert exp.status_code == 200
    assert "Order ID" in exp.text


def test_workspace_isolation_and_rbac(client: TestClient, admin_headers: dict):
    # Viewer cannot invite users or trigger ML training
    v_res = client.post("/api/v1/auth/login", json={"email": "viewer@revenueiq.app", "password": "RevenueIQ#Viewer2026"})
    assert v_res.status_code == 200
    v_headers = {"Authorization": f"Bearer {v_res.json()['access_token']}"}
    assert client.get("/api/v1/dashboard/overview", headers=v_headers).status_code == 200
    assert client.get("/api/v1/users", headers=v_headers).status_code == 403
    assert client.post("/api/v1/forecasting/train", json={"target": "revenue", "horizon_days": 30}, headers=v_headers).status_code == 403

    # Register isolated workspace — must NOT see demo workspace datasets
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "isolated_test@example.com",
            "password": "StrongPassword#123",
            "full_name": "Isolated Owner",
            "workspace_name": "Isolated Corp",
        },
    )
    if reg.status_code == 201:
        iso_headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        assert client.get("/api/v1/datasets", headers=iso_headers).json() == []


def test_csv_formula_injection_sanitization():
    assert sanitize_spreadsheet_cell("=SUM(A1:A2)") == "'=SUM(A1:A2)"
    assert sanitize_spreadsheet_cell("+cmd|' /C calc'!A0").startswith("'")
    assert sanitize_spreadsheet_cell("@evil").startswith("'")
    assert sanitize_spreadsheet_cell("RevenueIQ") == "RevenueIQ"


def test_import_preview_validation(client: TestClient, admin_headers: dict):
    csv_bytes = b"order_id,order_date,customer_name,region,product_name,quantity,unit_price\nORD-1,2026-01-15,Acme,North America,Cloud Core,2,1500\n"
    res = client.post(
        "/api/v1/imports/preview",
        files={"file": ("test.csv", io.BytesIO(csv_bytes), "text/csv")},
        headers=admin_headers,
    )
    assert res.status_code == 200
    data = res.json()
    assert data["total_rows"] == 1
    assert data["suggested_mapping"]["order_date"] == "order_date"
    assert data["suggested_mapping"]["unit_price"] == "unit_price"
