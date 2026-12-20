from __future__ import annotations

import io
import uuid
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.import_service import (
    detect_column_mapping,
    detect_date_ambiguity,
    parse_date_value,
    parse_number,
)


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def fresh_ws_headers(client: TestClient):
    email = f"qa_{uuid.uuid4().hex[:8]}@example.com"
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword#123",
            "full_name": "QA Tester",
            "workspace_name": f"QA Workspace {uuid.uuid4().hex[:6]}",
        },
    )
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_empty_workspace_returns_200_no_dataset(client: TestClient, fresh_ws_headers: dict):
    r = client.get("/api/v1/dashboard/overview", headers=fresh_ws_headers)
    assert r.status_code == 200
    assert r.json()["empty"] is True
    assert r.json()["state"] == "no_dataset"


def test_international_number_and_currency_parsing():
    assert parse_number("₹1,25,000")[0] == 125000.0
    assert parse_number("$12,500.50")[0] == 12500.5
    assert parse_number("(450.25)")[0] == -450.25
    val, is_pct = parse_number("15%")
    assert val == 15.0 and is_pct is True
    assert parse_number("not-a-number")[0] is None


def test_ambiguous_date_detection_and_order():
    s = pd.Series(["03/05/2025", "04/06/2025", "07/08/2025"])
    assert detect_date_ambiguity(s)["ambiguous"] is True
    assert parse_date_value("03/05/2025", "DMY").month == 5
    assert parse_date_value("03/05/2025", "MDY").month == 3


def test_semantic_mapping_rejects_false_matches():
    cols = [
        "ProductCategory", "Region", "CustomerSegment", "ProductionCost",
        "MarketingSpend", "CompetitorPrice", "SalesRevenue",
    ]
    m = detect_column_mapping(cols)
    assert m["total_revenue"]["column"] == "SalesRevenue"
    assert m["total_cost"]["column"] == "ProductionCost"
    assert m["category"]["column"] == "ProductCategory"
    assert m["customer_segment"]["column"] == "CustomerSegment"
    assert m["region"]["column"] == "Region"
    assert "unit_price" not in m  # CompetitorPrice must NEVER match unit_price!
    assert "customer_name" not in m  # CustomerSegment must NEVER match customer_name!
    assert "product_name" not in m  # ProductCategory must NOT duplicate onto product_name!


def test_real_realistic_csv_import_end_to_end(client: TestClient, fresh_ws_headers: dict):
    csv_path = Path(r"C:\Users\Kaushik\Downloads\realistic_linear_regression_dataset.csv")
    if not csv_path.exists():
        pytest.skip("Local realistic_linear_regression_dataset.csv not present")

    raw = csv_path.read_bytes()
    df_truth = pd.read_csv(io.BytesIO(raw))
    expected_rev = round(float(df_truth["SalesRevenue"].sum()), 2)

    stage = client.post(
        "/api/v1/imports/stage",
        files={"file": (csv_path.name, io.BytesIO(raw), "text/csv")},
        headers=fresh_ws_headers,
    )
    assert stage.status_code == 200, stage.text
    prof = stage.json()
    assert prof["total_rows"] == 2000

    val = client.post(
        "/api/v1/imports/validate",
        json={"upload_token": prof["upload_token"], "mapping": prof["suggested_mapping"]},
        headers=fresh_ws_headers,
    )
    assert val.status_code == 200, val.text
    v = val.json()
    assert v["valid_rows"] == 2000
    assert v["invalid_rows"] == 0

    idem = f"idem-{uuid.uuid4().hex}"
    commit = client.post(
        "/api/v1/imports/commit",
        json={
            "upload_token": prof["upload_token"],
            "dataset_name": "Regression Sales Test",
            "currency": "USD",
            "mapping": prof["suggested_mapping"],
            "idempotency_key": idem,
        },
        headers=fresh_ws_headers,
    )
    assert commit.status_code == 200, commit.text
    c = commit.json()
    assert c["status"] == "completed"
    assert c["imported_rows"] == 2000

    # Replay idempotency check
    replay = client.post(
        "/api/v1/imports/commit",
        json={
            "upload_token": prof["upload_token"],
            "dataset_name": "Regression Sales Test",
            "currency": "USD",
            "mapping": prof["suggested_mapping"],
            "idempotency_key": idem,
        },
        headers=fresh_ws_headers,
    ).json()
    assert replay.get("idempotent_replay") is True

    # Verify executive overview matches exact source sum!
    ov = client.get(f"/api/v1/dashboard/overview?dataset_id={c['dataset_id']}", headers=fresh_ws_headers).json()
    assert ov["empty"] is False
    assert abs(ov["kpis"]["total_revenue"] - expected_rev) < 5.0
    assert ov["dataset"]["has_date_data"] is False

    # Forecasting must honestly refuse undated dataset!
    fc = client.get(f"/api/v1/forecasting/latest?dataset_id={c['dataset_id']}", headers=fresh_ws_headers).json()
    assert fc.get("state") == "unsupported_module"


def test_real_adidas_xlsx_import_end_to_end(client: TestClient, fresh_ws_headers: dict):
    xlsx_path = Path(r"C:\Users\Kaushik\Downloads\archive (2)\Adidas US Sales Datasets.xlsx")
    if not xlsx_path.exists():
        pytest.skip("Local Adidas US Sales Datasets.xlsx not present")

    raw = xlsx_path.read_bytes()
    stage = client.post(
        "/api/v1/imports/stage",
        files={"file": (xlsx_path.name, io.BytesIO(raw), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=fresh_ws_headers,
    )
    assert stage.status_code == 200, stage.text
    prof = stage.json()
    assert prof["sheets"] == ["Data Sales Adidas"]
    assert prof["header_row"] == 4
    assert prof["total_rows"] == 9648
    assert prof["suggested_mapping"]["total_revenue"] == "Total Sales"
    assert prof["suggested_mapping"]["order_date"] == "Invoice Date"

    val = client.post(
        "/api/v1/imports/validate",
        json={
            "upload_token": prof["upload_token"],
            "sheet_name": prof["selected_sheet"],
            "header_row": prof["header_row"],
            "mapping": prof["suggested_mapping"],
        },
        headers=fresh_ws_headers,
    ).json()
    assert val["valid_rows"] == 9648
    assert val["invalid_rows"] == 0

    commit = client.post(
        "/api/v1/imports/commit",
        json={
            "upload_token": prof["upload_token"],
            "dataset_name": "Adidas US Sales",
            "currency": "USD",
            "sheet_name": prof["selected_sheet"],
            "header_row": prof["header_row"],
            "mapping": prof["suggested_mapping"],
        },
        headers=fresh_ws_headers,
    ).json()
    assert commit["status"] == "completed"
    assert commit["imported_rows"] == 9648

    ov = client.get(f"/api/v1/dashboard/overview?dataset_id={commit['dataset_id']}", headers=fresh_ws_headers).json()
    assert ov["empty"] is False
    assert ov["kpis"]["total_orders"] == 9648
    # Verify Total Sales was NOT double-multiplied by Units Sold!
    assert 800_000_000 < ov["kpis"]["total_revenue"] < 950_000_000


def test_multiline_order_and_partial_approval_and_rejected_csv(client: TestClient, fresh_ws_headers: dict):
    csv_bytes = (
        "InvoiceNo,InvoiceDate,Product,Quantity,UnitPrice,CustomerID,Country\n"
        "INV-1,2026-01-10,Laptop,1,1200,C1,USA\n"
        "INV-1,2026-01-10,Mouse,2,25,C1,USA\n"
        "C-INV-2,2026-01-11,Laptop,1,-1200,C1,USA\n"
        "INV-BAD,NOT_A_DATE,Keyboard,1,80,C2,UK\n"
    ).encode("utf-8")

    stage = client.post("/api/v1/imports/stage", files={"file": ("retail.csv", io.BytesIO(csv_bytes), "text/csv")}, headers=fresh_ws_headers).json()
    val = client.post("/api/v1/imports/validate", json={"upload_token": stage["upload_token"], "mapping": stage["suggested_mapping"]}, headers=fresh_ws_headers).json()
    assert val["valid_rows"] == 3
    assert val["invalid_rows"] == 1
    assert val["duplicate_candidates"] == 0  # INV-1 Laptop + INV-1 Mouse NOT falsely flagged!

    # Without explicit approval, partial import pauses cleanly
    blocked = client.post(
        "/api/v1/imports/commit",
        json={"upload_token": stage["upload_token"], "mapping": stage["suggested_mapping"], "allow_partial": False},
        headers=fresh_ws_headers,
    ).json()
    assert blocked["status"] == "failed"
    assert blocked["dataset_id"] is None

    # Rejected CSV downloadable
    rej = client.get(f"/api/v1/imports/jobs/{blocked['job_id']}/rejected-csv", headers=fresh_ws_headers)
    assert rej.status_code == 200
    assert "INV-BAD" in rej.text

    # With explicit approval, valid rows import cleanly
    ok = client.post(
        "/api/v1/imports/commit",
        json={"upload_token": stage["upload_token"], "dataset_name": "Retail Partial", "mapping": stage["suggested_mapping"], "allow_partial": True},
        headers=fresh_ws_headers,
    ).json()
    assert ok["status"] == "completed"
    assert ok["imported_rows"] == 3


def test_empty_and_unsupported_files_rejected(client: TestClient, fresh_ws_headers: dict):
    r_empty = client.post("/api/v1/imports/stage", files={"file": ("empty.csv", io.BytesIO(b""), "text/csv")}, headers=fresh_ws_headers)
    assert r_empty.status_code == 400
    r_bad = client.post("/api/v1/imports/stage", files={"file": ("virus.exe", io.BytesIO(b"MZ"), "application/octet-stream")}, headers=fresh_ws_headers)
    assert r_bad.status_code == 400


def test_cp1252_late_byte_csv_parses_cleanly(client: TestClient, fresh_ws_headers: dict):
    header = "Order ID,Order Date,City,Product Name,Quantity,Sales\n"
    filler = ("ORD-1,2026-01-10,New York,Laptop,1,1000\n" * 1800)  # > 70 KB pure ASCII
    late_cp1252_row = "ORD-9999,2026-02-15,Münster,Chair,2,250\n"
    raw = (header + filler + late_cp1252_row).encode("cp1252")
    assert raw.find(b"\xfc") > 32768
    res = client.post(
        "/api/v1/imports/stage",
        files={"file": ("superstore_cp1252.csv", io.BytesIO(raw), "text/csv")},
        headers=fresh_ws_headers,
    )
    assert res.status_code == 200, res.text
    prof = res.json()
    assert prof["total_rows"] == 1801
    assert "cp1252" in prof["parse_note"]
