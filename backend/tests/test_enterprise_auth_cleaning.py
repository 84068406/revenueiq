from __future__ import annotations

import io
import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.security import hash_password, validate_password_policy, verify_password
from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_readiness_and_security_headers(client: TestClient):
    res = client.get("/ready")
    assert res.status_code == 200
    assert res.json()["status"] == "ready"
    assert "X-Request-ID" in res.headers
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert "default-src" in res.headers.get("Content-Security-Policy", "")


def test_password_policy_and_argon2id():
    assert validate_password_policy("short1!") != []
    assert validate_password_policy("alllowercase123!") != []
    assert validate_password_policy("ALLUPPERCASE123!") != []
    assert validate_password_policy("NoNumbersHere!!") != []
    assert validate_password_policy("NoSpecialChar12") != []
    assert validate_password_policy("Password123!") != []
    assert validate_password_policy("RevenueIQ#Enterprise2026") == []

    h = hash_password("RevenueIQ#Enterprise2026")
    assert h.startswith("$argon2")
    assert verify_password("RevenueIQ#Enterprise2026", h) is True
    assert verify_password("WrongPassword#2026", h) is False


def test_full_auth_reset_verify_and_session_revocation(client: TestClient):
    email = f"sec_{uuid.uuid4().hex[:8]}@example.com"
    pwd1 = "FirstStrongPass#2026"
    pwd2 = "SecondStrongPass#2027"

    # Register
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": pwd1, "full_name": "Security QA", "workspace_name": "Sec Corp"},
    )
    assert reg.status_code == 201, reg.text
    old_token = reg.json()["access_token"]
    old_headers = {"Authorization": f"Bearer {old_token}"}
    assert reg.json()["user"]["email_verified"] is False

    # Inspect dev email outbox for verification token (never fakes delivery!)
    outbox = client.get("/api/v1/auth/dev-outbox").json()
    verify_entry = next(e for e in outbox if e["to_email"] == email and e["template_type"] == "verify_email")
    verify_token = verify_entry["action_url"].split("token=")[1]
    assert verify_entry["delivery_status"] == "logged_dev_only"

    # Verify email
    v_res = client.post("/api/v1/auth/verify-email", json={"token": verify_token})
    assert v_res.status_code == 200
    assert client.get("/api/v1/auth/me", headers=old_headers).json()["email_verified"] is True

    # Forgot password -> anti-enumeration & dev outbox token
    fp = client.post("/api/v1/auth/forgot-password", json={"email": email})
    assert fp.status_code == 200
    outbox2 = client.get("/api/v1/auth/dev-outbox").json()
    reset_entry = next(e for e in outbox2 if e["to_email"] == email and e["template_type"] == "password_reset")
    reset_token = reset_entry["action_url"].split("token=")[1]

    # Reset password
    rst = client.post("/api/v1/auth/reset-password", json={"token": reset_token, "new_password": pwd2})
    assert rst.status_code == 200, rst.text

    # Token cannot be reused
    reuse = client.post("/api/v1/auth/reset-password", json={"token": reset_token, "new_password": "ThirdStrongPass#2028"})
    assert reuse.status_code == 400

    # Prior session token MUST be revoked immediately!
    assert client.get("/api/v1/auth/me", headers=old_headers).status_code == 401

    # Old password rejected, new password accepted
    assert client.post("/api/v1/auth/login", json={"email": email, "password": pwd1}).status_code == 401
    login_new = client.post("/api/v1/auth/login", json={"email": email, "password": pwd2, "remember_me": True})
    assert login_new.status_code == 200
    new_headers = {"Authorization": f"Bearer {login_new.json()['access_token']}"}

    # Create & switch workspace
    ws2 = client.post("/api/v1/auth/workspaces", json={"name": "Second Org", "base_currency": "INR"}, headers=new_headers)
    assert ws2.status_code == 201
    assert ws2.json()["user"]["workspace_name"] == "Second Org"
    ws2_headers = {"Authorization": f"Bearer {ws2.json()['access_token']}"}

    # Logout all devices revokes token
    assert client.post("/api/v1/auth/logout-all-devices", headers=ws2_headers).status_code == 200
    assert client.get("/api/v1/auth/me", headers=ws2_headers).status_code == 401


def test_smart_clean_and_auto_clean_import_indian_messy_csv(client: TestClient):
    email = f"clean_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "CleanStrongPass#2026", "full_name": "Clean Owner", "workspace_name": "Bharat Retail"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    messy_csv = (
        "  Order ID  ,Order Date,Customer Name,City,Product,Quantity,Total Sales,Operating Profit,Operating Margin\n"
        "INV-101,2026-01-10,  Sharma Traders  ,Mumbai,Smartphone,2,\"₹1,25,000\",\"₹22,500\",18%\n"
        "INV-102,2026-01-12,Patel Mart,Pune,Laptop,1,\"₹85,000\",\"₹15,000\",17.6%\n"
        "INV-103,2026-01-15,N/A,Delhi,Headphones,3,\"₹9,000\",\"(500)\",-5.5%\n"
        "INV-101,2026-01-10,  Sharma Traders  ,Mumbai,Smartphone,2,\"₹1,25,000\",\"₹22,500\",18%\n"  # exact dup candidate
        "        ,        ,        ,        ,        ,        ,        ,        ,        \n"  # blank row
    ).encode("utf-8-sig")

    stage = client.post(
        "/api/v1/imports/stage",
        files={"file": ("messy_india.csv", io.BytesIO(messy_csv), "text/csv")},
        headers=headers,
    )
    assert stage.status_code == 200, stage.text
    token = stage.json()["upload_token"]

    auto = client.post(
        "/api/v1/cleaning/auto-clean-import",
        json={"upload_token": token, "dataset_name": "Bharat Retail Jan 2026", "currency": "INR"},
        headers=headers,
    )
    assert auto.status_code == 200, auto.text
    data = auto.json()
    assert data["status"] == "completed", data
    clean = data["cleaning"]
    assert clean["formatting_fixed"] > 0
    assert clean["duplicates_flagged"] >= 1
    assert data["import"]["imported_rows"] == 4  # exact dup flagged, NOT silently deleted!

    # Verify download cleaned CSV, JSON report, and undo
    run_id = clean["run_id"]
    dl_csv = client.get(f"/api/v1/cleaning/runs/{run_id}/download-cleaned", headers=headers)
    assert dl_csv.status_code == 200
    assert "125000" in dl_csv.text

    dl_rep = client.get(f"/api/v1/cleaning/runs/{run_id}/download-report", headers=headers)
    assert dl_rep.status_code == 200
    assert "scoring_formula" in dl_rep.text

    undo = client.post(f"/api/v1/cleaning/runs/{run_id}/undo", headers=headers)
    assert undo.status_code == 200
    assert undo.json()["status"] == "undone"
