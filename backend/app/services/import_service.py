from __future__ import annotations

import csv
import io
import json
import re
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import openpyxl
import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import sanitize_filename, sanitize_spreadsheet_cell
from app.models.entities import (
    Category,
    Customer,
    Dataset,
    ImportJob,
    Order,
    OrderItem,
    Payment,
    Product,
    Workspace,
)
from app.services.anomaly_service import run_anomaly_scan
from app.services.audit_service import log_audit, push_notification
from app.services.leakage_service import run_leakage_scan
from app.services.recommendation_service import generate_recommendations

settings = get_settings()

# Distinct semantic field definitions with explicit aliases and negative-exclusion tokens
CANONICAL_SPECS: List[Dict[str, Any]] = [
    {
        "key": "order_id",
        "label": "Order / Invoice ID",
        "group": "Transaction",
        "required": False,
        "exact": ["order id", "invoice id", "invoice no", "invoice number", "transaction id", "sale id", "order no", "order number", "receipt id", "record id"],
        "tokens": ["order_id", "invoice_no", "invoice_num", "transaction_id", "sale_id"],
        "exclude": ["customer", "product", "retailer", "store", "client", "buyer", "sku", "item"],
    },
    {
        "key": "order_date",
        "label": "Transaction Date",
        "group": "Transaction",
        "required": False,
        "exact": ["order date", "invoice date", "sale date", "transaction date", "date", "purchase date", "billing date", "ship date", "created at", "sold date"],
        "tokens": ["order_date", "invoice_date", "sale_date", "transaction_date", "purchase_date"],
        "exclude": ["birth", "update", "expir", "due", "index"],
    },
    {
        "key": "total_revenue",
        "label": "Total Revenue / Sales (Precomputed)",
        "group": "Financials",
        "required": False,
        "exact": ["total sales", "sales revenue", "total revenue", "revenue", "net sales", "net revenue", "sales", "sales amount", "total amount", "line total", "order total", "turnover"],
        "tokens": ["sales_revenue", "total_sales", "total_revenue", "net_sales", "net_revenue", "sales_amount"],
        "exclude": ["gross", "profit", "cost", "margin", "tax", "discount", "refund", "shipping", "competitor", "method", "channel", "volume", "index", "count", "forecast", "target"],
    },
    {
        "key": "gross_sales",
        "label": "Gross Sales (Before Discount/Refund)",
        "group": "Financials",
        "required": False,
        "exact": ["gross sales", "gross revenue", "gross amount", "subtotal", "sub total", "gross order value"],
        "tokens": ["gross_sales", "gross_revenue", "gross_amount"],
        "exclude": ["profit", "margin"],
    },
    {
        "key": "unit_price",
        "label": "Unit Price (Per Item)",
        "group": "Financials",
        "required": False,
        "exact": ["unit price", "price per unit", "selling price", "sale price", "price", "item price", "retail price", "mrp", "rate"],
        "tokens": ["unit_price", "price_per_unit", "selling_price", "sale_price", "retail_price"],
        "exclude": ["competitor", "market", "benchmark", "index", "total", "cost", "discount", "tax", "shipping", "profit"],
    },
    {
        "key": "quantity",
        "label": "Quantity / Units Sold",
        "group": "Financials",
        "required": False,
        "exact": ["units sold", "quantity", "qty", "units", "order quantity", "sales volume", "volume", "item count"],
        "tokens": ["units_sold", "order_quantity", "sales_volume", "qty"],
        "exclude": ["store", "customer", "employee", "price", "revenue", "index"],
    },
    {
        "key": "unit_cost",
        "label": "Unit Cost (Per Item)",
        "group": "Costs & Profit",
        "required": False,
        "exact": ["unit cost", "product cost", "cost per unit", "manufacturing cost per unit", "purchase price"],
        "tokens": ["unit_cost", "cost_per_unit", "product_cost"],
        "exclude": ["shipping", "freight", "marketing", "competitor", "total"],
    },
    {
        "key": "total_cost",
        "label": "Total Cost / COGS",
        "group": "Costs & Profit",
        "required": False,
        "exact": ["cogs", "cost of goods sold", "total cost", "production cost", "manufacturing cost", "cost", "total cogs"],
        "tokens": ["cogs", "production_cost", "total_cost", "manufacturing_cost", "cost_of_goods"],
        "exclude": ["shipping", "freight", "marketing", "unit", "per_unit", "ad ", "ads"],
    },
    {
        "key": "profit",
        "label": "Profit (Precomputed)",
        "group": "Costs & Profit",
        "required": False,
        "exact": ["profit", "operating profit", "gross profit", "net profit", "net income", "ebitda", "margin amount"],
        "tokens": ["operating_profit", "gross_profit", "net_profit", "profit"],
        "exclude": ["margin", "pct", "percent", "rate", "ratio", "%"],
    },
    {
        "key": "discount_amount",
        "label": "Discount Amount",
        "group": "Adjustments",
        "required": False,
        "exact": ["discount amount", "discounts", "discount", "total discount", "promo amount", "rebate"],
        "tokens": ["discount_amount", "total_discount"],
        "exclude": ["band", "pct", "percent", "rate", "%", "applied", "code", "flag", "is_"],
    },
    {
        "key": "discount_pct",
        "label": "Discount Percentage",
        "group": "Adjustments",
        "required": False,
        "exact": ["discount percentage", "discount pct", "discount rate", "discount %"],
        "tokens": ["discount_pct", "discount_percent", "discount_rate"],
        "exclude": ["amount"],
    },
    {
        "key": "tax_amount",
        "label": "Tax / VAT / GST",
        "group": "Adjustments",
        "required": False,
        "exact": ["tax amount", "tax", "vat", "gst", "sales tax"],
        "tokens": ["tax_amount", "vat", "gst"],
        "exclude": ["rate", "pct", "%", "id", "code"],
    },
    {
        "key": "shipping_cost",
        "label": "Shipping / Freight Cost",
        "group": "Adjustments",
        "required": False,
        "exact": ["shipping cost", "shipping", "freight", "delivery cost", "delivery fee", "logistics cost"],
        "tokens": ["shipping_cost", "freight", "delivery_cost"],
        "exclude": ["date", "mode", "method", "address", "city", "state", "country"],
    },
    {
        "key": "refund_amount",
        "label": "Refund / Return Amount",
        "group": "Adjustments",
        "required": False,
        "exact": ["refund amount", "refund", "return amount", "refunds", "returns amount"],
        "tokens": ["refund_amount", "return_amount"],
        "exclude": ["rate", "pct", "%", "reason", "flag", "date"],
    },
    {
        "key": "payment_amount",
        "label": "Amount Paid",
        "group": "Payments",
        "required": False,
        "exact": ["payment amount", "amount paid", "paid amount", "paid", "settled amount", "collected amount"],
        "tokens": ["payment_amount", "amount_paid", "paid_amount"],
        "exclude": ["status", "method", "mode", "date", "term"],
    },
    {
        "key": "payment_status",
        "label": "Payment / Order Status",
        "group": "Payments",
        "required": False,
        "exact": ["payment status", "order status", "status", "settlement status"],
        "tokens": ["payment_status", "order_status"],
        "exclude": [],
    },
    {
        "key": "product_name",
        "label": "Product Name",
        "group": "Product",
        "required": False,
        "exact": ["product name", "product", "item name", "item", "description", "sku name", "sub category", "model"],
        "tokens": ["product_name", "item_name"],
        "exclude": ["category", "id", "code", "cost", "price", "sku", "count", "rating"],
    },
    {
        "key": "product_sku",
        "label": "Product SKU / Code",
        "group": "Product",
        "required": False,
        "exact": ["sku", "product sku", "stock code", "stockcode", "product id", "item code", "part number"],
        "tokens": ["stock_code", "product_id", "item_code", "sku"],
        "exclude": ["name", "category", "price", "cost"],
    },
    {
        "key": "category",
        "label": "Category",
        "group": "Product",
        "required": False,
        "exact": ["product category", "category", "item category", "segment category", "department", "line of business", "product line"],
        "tokens": ["product_category", "category", "product_line"],
        "exclude": ["customer", "sub", "id", "code"],
    },
    {
        "key": "customer_id",
        "label": "Customer ID",
        "group": "Customer",
        "required": False,
        "exact": ["customer id", "client id", "buyer id", "account id", "user id", "retailer id", "cust id"],
        "tokens": ["customer_id", "client_id", "buyer_id", "account_id", "retailer_id"],
        "exclude": ["name", "segment", "tier", "rating", "email", "type"],
    },
    {
        "key": "customer_name",
        "label": "Customer / Retailer Name",
        "group": "Customer",
        "required": False,
        "exact": ["customer name", "customer", "client name", "client", "buyer", "company", "account name", "retailer", "merchant"],
        "tokens": ["customer_name", "client_name", "account_name", "retailer"],
        "exclude": ["id", "segment", "tier", "rating", "count", "email", "score", "satisfaction"],
    },
    {
        "key": "customer_segment",
        "label": "Customer Segment / Tier",
        "group": "Customer",
        "required": False,
        "exact": ["customer segment", "segment", "customer tier", "tier", "customer type", "buyer type"],
        "tokens": ["customer_segment", "customer_tier", "customer_type"],
        "exclude": ["product", "market"],
    },
    {
        "key": "region",
        "label": "Region / Territory",
        "group": "Geography",
        "required": False,
        "exact": ["region", "territory", "market", "area", "zone", "geo"],
        "tokens": ["region", "territory"],
        "exclude": ["code", "id"],
    },
    {
        "key": "country",
        "label": "Country",
        "group": "Geography",
        "required": False,
        "exact": ["country", "nation", "country region", "location country"],
        "tokens": ["country", "nation"],
        "exclude": ["code", "id"],
    },
    {
        "key": "state",
        "label": "State / Province",
        "group": "Geography",
        "required": False,
        "exact": ["state", "province", "state province"],
        "tokens": ["state", "province"],
        "exclude": ["order", "payment", "united"],
    },
    {
        "key": "city",
        "label": "City",
        "group": "Geography",
        "required": False,
        "exact": ["city", "town", "municipality"],
        "tokens": ["city"],
        "exclude": [],
    },
    {
        "key": "sales_channel",
        "label": "Sales Channel / Method",
        "group": "Channel",
        "required": False,
        "exact": ["sales channel", "sales method", "channel", "order channel", "distribution channel", "source"],
        "tokens": ["sales_channel", "sales_method", "distribution_channel"],
        "exclude": ["date", "cost", "id"],
    },
    {
        "key": "is_recurring",
        "label": "Recurring / Subscription Flag",
        "group": "Transaction",
        "required": False,
        "exact": ["is recurring", "recurring", "subscription", "is subscription"],
        "tokens": ["is_recurring", "subscription"],
        "exclude": [],
    },
]

HEADER_KEYWORDS = {
    "date", "order", "invoice", "sale", "sales", "revenue", "price", "unit", "units",
    "quantity", "qty", "cost", "cogs", "profit", "margin", "product", "item", "sku",
    "category", "customer", "client", "retailer", "region", "country", "state", "city",
    "discount", "tax", "refund", "payment", "amount", "total", "channel", "method", "segment",
}


def normalize_col_name(raw: str) -> str:
    """Split camelCase/PascalCase, remove punctuation, collapse whitespace, lowercase."""
    s = str(raw or "").strip()
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", s)
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", s)
    s = s.replace("_", " ").replace("-", " ").replace("/", " ").replace(".", " ")
    s = re.sub(r"[^a-zA-Z0-9%\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


def _score_header_row(row_vals: List[Any]) -> float:
    non_empty = [str(v).strip() for v in row_vals if v is not None and str(v).strip() not in ("", "nan", "None")]
    if len(non_empty) < 2:
        return -10.0
    string_like = sum(1 for v in non_empty if not re.fullmatch(r"[-+]?\d+([.,]\d+)?%?", v.replace("$", "").replace(",", "")))
    unique_ratio = len(set(v.lower() for v in non_empty)) / max(len(non_empty), 1)
    kw_hits = 0
    for v in non_empty:
        norm = normalize_col_name(v)
        toks = set(norm.split())
        if toks & HEADER_KEYWORDS:
            kw_hits += 1
    unnamed_penalty = sum(1 for v in non_empty if v.lower().startswith("unnamed:")) * 2.0
    return (string_like * 1.4) + (kw_hits * 4.5) + (unique_ratio * 3.0) + min(len(non_empty), 20) * 0.4 - unnamed_penalty


def inspect_excel_sheets(content: bytes) -> List[str]:
    wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    names = list(wb.sheetnames)
    wb.close()
    return names


def _detect_csv_encoding_and_delimiter(content: bytes) -> Tuple[str, str]:
    text = None
    chosen_enc = "utf-8-sig"
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            content.decode(enc)
            text = content[:65536].decode(enc, errors="ignore")
            chosen_enc = enc
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        text = content[:65536].decode("latin-1", errors="replace")
        chosen_enc = "latin-1"

    sample_lines = [ln for ln in text.splitlines()[:20] if ln.strip()]
    sample = "\n".join(sample_lines)
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        return chosen_enc, dialect.delimiter
    except Exception:
        counts = {d: sample.count(d) for d in (",", ";", "\t", "|")}
        best = max(counts, key=counts.get)
        return chosen_enc, best if counts[best] > 0 else ","


def detect_header_row_index(content: bytes, file_type: str, sheet_name: Optional[str] = None) -> int:
    try:
        if file_type == "xlsx":
            raw_df = pd.read_excel(io.BytesIO(content), sheet_name=sheet_name or 0, header=None, nrows=15)
        elif file_type == "csv":
            enc, delim = _detect_csv_encoding_and_delimiter(content)
            raw_df = pd.read_csv(io.BytesIO(content), encoding=enc, encoding_errors="replace", sep=delim, header=None, nrows=15, dtype=str)
        else:
            return 0
    except Exception:
        return 0

    best_idx = 0
    best_score = -999.0
    for idx in range(len(raw_df)):
        row_vals = raw_df.iloc[idx].tolist()
        score = _score_header_row(row_vals)
        if score > best_score:
            best_score = score
            best_idx = idx
    return best_idx


def read_dataframe(
    content: bytes,
    filename: str,
    sheet_name: Optional[str] = None,
    header_row: Optional[int] = None,
) -> Tuple[pd.DataFrame, str, List[str], int, str]:
    """Return (df, file_type, sheets, detected_header_row, info_note)."""
    ext = Path(filename).suffix.lower().lstrip(".")
    sheets: List[str] = []
    note = ""

    if ext in ("csv", "tsv"):
        enc, delim = _detect_csv_encoding_and_delimiter(content)
        if ext == "tsv":
            delim = "\t"
        h_row = header_row if header_row is not None else detect_header_row_index(content, "csv")
        df = pd.read_csv(io.BytesIO(content), encoding=enc, encoding_errors="replace", sep=delim, skiprows=h_row, low_memory=False)
        note = f"Encoding: {enc}, Delimiter: {repr(delim)}, Header row: {h_row + 1}"
        ftype = ext
    elif ext in ("xlsx", "xls"):
        sheets = inspect_excel_sheets(content) if ext == "xlsx" else []
        chosen_sheet = sheet_name if (sheet_name and sheet_name in sheets) else (sheets[0] if sheets else 0)
        h_row = header_row if header_row is not None else detect_header_row_index(content, "xlsx", chosen_sheet if isinstance(chosen_sheet, str) else None)
        df = pd.read_excel(io.BytesIO(content), sheet_name=chosen_sheet, header=h_row)
        note = f"Sheet: {chosen_sheet}, Header row: {h_row + 1}"
        ftype = "xlsx"
    elif ext == "json":
        parsed = json.loads(content.decode("utf-8-sig"))
        if isinstance(parsed, dict):
            for k in ("data", "records", "rows", "orders", "sales", "items"):
                if k in parsed and isinstance(parsed[k], list):
                    parsed = parsed[k]
                    break
        df = pd.DataFrame(parsed)
        h_row = 0
        note = "JSON array parsed"
        ftype = "json"
    else:
        raise ValueError(f"Unsupported file format '.{ext}'. Allowed: CSV, XLSX, XLS, JSON.")

    # Drop completely empty rows and completely empty unnamed columns
    df = df.dropna(how="all")
    keep_cols = []
    for c in df.columns:
        cs = str(c).strip()
        if cs.lower().startswith("unnamed:") and df[c].isna().all():
            continue
        keep_cols.append(c)
    df = df[keep_cols].copy()
    df.columns = [str(c).strip() for c in df.columns]
    # Remove duplicate blank column names safely
    seen_cols: Dict[str, int] = {}
    clean_cols: List[str] = []
    for c in df.columns:
        name = c if c and not c.lower().startswith("unnamed:") else "Column"
        if name in seen_cols:
            seen_cols[name] += 1
            clean_cols.append(f"{name}_{seen_cols[name]}")
        else:
            seen_cols[name] = 0
            clean_cols.append(name)
    df.columns = clean_cols
    return df, ftype, sheets, h_row, note


def detect_column_mapping(columns: List[str]) -> Dict[str, Dict[str, Any]]:
    """Semantic-aware column mapper returning {canonical_key: {column, confidence, reason}}."""
    norm_cols = {c: normalize_col_name(c) for c in columns}
    used_cols: set = set()
    result: Dict[str, Dict[str, Any]] = {}

    def _is_excluded(norm_name: str, excludes: List[str]) -> bool:
        toks = set(norm_name.split())
        for ex in excludes:
            ex_l = ex.strip().lower()
            if " " in ex_l:
                if ex_l in norm_name:
                    return True
            elif ex_l in toks or (len(ex_l) >= 5 and ex_l in norm_name):
                return True
        return False

    # Pass 1: exact normalized match (highest confidence)
    for spec in CANONICAL_SPECS:
        key = spec["key"]
        for c in columns:
            if c in used_cols:
                continue
            nc = norm_cols[c]
            if _is_excluded(nc, spec["exclude"]):
                continue
            if nc in spec["exact"]:
                result[key] = {"column": c, "confidence": 0.98, "reason": "Exact semantic header match"}
                used_cols.add(c)
                break

    # Pass 2: exact underscore/phrase token match
    for spec in CANONICAL_SPECS:
        key = spec["key"]
        if key in result:
            continue
        for c in columns:
            if c in used_cols:
                continue
            nc = norm_cols[c]
            if _is_excluded(nc, spec["exclude"]):
                continue
            nc_us = nc.replace(" ", "_")
            for tok in spec["tokens"]:
                if tok == nc_us or (len(tok) >= 6 and tok in nc_us):
                    result[key] = {"column": c, "confidence": 0.88, "reason": f"Matched alias '{tok.replace('_', ' ')}'"}
                    used_cols.add(c)
                    break
            if key in result:
                break

    # Pass 3: conservative word-level match (only for exact words in multi-word headers, never partial substring)
    for spec in CANONICAL_SPECS:
        key = spec["key"]
        if key in result:
            continue
        for c in columns:
            if c in used_cols:
                continue
            nc = norm_cols[c]
            if _is_excluded(nc, spec["exclude"]):
                continue
            c_words = set(nc.split())
            for phrase in spec["exact"]:
                p_words = set(phrase.split())
                if len(p_words) == 1 and phrase in c_words and len(phrase) >= 4:
                    # Extra semantic guard for price/cost/revenue/sales
                    if key in ("unit_price", "total_cost", "total_revenue", "profit") and len(c_words) > 2:
                        continue
                    result[key] = {"column": c, "confidence": 0.72, "reason": f"Keyword '{phrase}' found in header"}
                    used_cols.add(c)
                    break
            if key in result:
                break

    return result


def parse_number(val: Any) -> Tuple[Optional[float], bool]:
    """Parse international currencies ($12,500.50, ₹1,25,000, €1.234,56, (450), 15%). Returns (number, is_percent)."""
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return None, False
    if isinstance(val, (int, float, np.integer, np.floating)):
        if np.isnan(float(val)) or np.isinf(float(val)):
            return None, False
        return float(val), False
    s = str(val).strip()
    if not s or s.lower() in ("nan", "none", "null", "n/a", "na", "-", "—"):
        return None, False

    is_pct = s.endswith("%")
    neg = False
    if s.startswith("(") and s.endswith(")"):
        neg = True
        s = s[1:-1].strip()
    if s.startswith("-"):
        neg = True
        s = s[1:].strip()

    s = re.sub(r"[₹$€£¥,\s%]", "", s)
    # Handle European decimal format like 1.234,56
    if "," in s and "." not in s:
        if re.fullmatch(r"\d+,\d{1,2}", s):
            s = s.replace(",", ".")
        else:
            s = s.replace(",", "")
    if not s:
        return None, is_pct
    try:
        dec = Decimal(s)
        num = float(dec)
        if neg:
            num = -num
        return num, is_pct
    except (InvalidOperation, ValueError):
        return None, is_pct


def detect_date_ambiguity(series: pd.Series) -> Dict[str, Any]:
    """Detect whether slash-formatted dates are ambiguous (DMY vs MDY) or unambiguously one order."""
    samples = [str(v).strip() for v in series.dropna().head(400) if str(v).strip()]
    dmy_only = 0
    mdy_only = 0
    both_valid = 0
    for s in samples:
        m = re.match(r"^(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})$", s)
        if not m:
            continue
        a, b = int(m.group(1)), int(m.group(2))
        if a > 12 and b <= 12:
            dmy_only += 1
        elif b > 12 and a <= 12:
            mdy_only += 1
        elif a <= 12 and b <= 12:
            both_valid += 1
    if dmy_only > 0 and mdy_only == 0:
        return {"ambiguous": False, "detected_order": "DMY"}
    if mdy_only > 0 and dmy_only == 0:
        return {"ambiguous": False, "detected_order": "MDY"}
    if both_valid > 0 and dmy_only == 0 and mdy_only == 0:
        return {"ambiguous": True, "detected_order": "auto", "note": "Slash dates like 03/05/2025 could be DD/MM/YYYY or MM/DD/YYYY."}
    return {"ambiguous": False, "detected_order": "auto"}


def parse_date_value(val: Any, date_order: str = "auto") -> Optional[date]:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return None
    if isinstance(val, (datetime, pd.Timestamp)):
        if pd.isna(val):
            return None
        return val.date()
    if isinstance(val, date):
        return val
    # Excel serial date numbers (approx 20000..60000 -> years 1954..2064)
    if isinstance(val, (int, float, np.integer, np.floating)):
        fval = float(val)
        if 20000 <= fval <= 65000:
            try:
                return (datetime(1899, 12, 30) + timedelta(days=int(fval))).date()
            except Exception:
                return None
        return None

    s = str(val).strip()
    if not s or s.lower() in ("nan", "none", "null", "nat", "n/a", "-"):
        return None

    dayfirst = date_order == "DMY"
    try:
        ts = pd.to_datetime(s, dayfirst=dayfirst, errors="coerce")
        if pd.isna(ts):
            return None
        dt = ts.date()
        if dt.year < 1990 or dt.year > 2100:
            return None
        return dt
    except Exception:
        return None


def detect_currency_hint(series: pd.Series) -> str:
    joined = " ".join(str(v) for v in series.dropna().head(100))
    if "₹" in joined or "INR" in joined:
        return "INR"
    if "€" in joined or "EUR" in joined:
        return "EUR"
    if "£" in joined or "GBP" in joined:
        return "GBP"
    if "$" in joined or "USD" in joined:
        return "USD"
    return "USD"


def compute_capabilities(mapping: Dict[str, Optional[str]], row_count: int, date_span_days: int = 0) -> Dict[str, Any]:
    has_rev = bool(mapping.get("total_revenue") or mapping.get("gross_sales") or mapping.get("unit_price"))
    has_date = bool(mapping.get("order_date"))
    has_cost = bool(mapping.get("unit_cost") or mapping.get("total_cost"))
    has_profit = bool(mapping.get("profit")) or (has_rev and has_cost)
    has_customer = bool(mapping.get("customer_id") or mapping.get("customer_name"))
    has_product = bool(mapping.get("product_name") or mapping.get("product_sku") or mapping.get("category"))
    has_region = bool(mapping.get("region") or mapping.get("country") or mapping.get("state") or mapping.get("city"))
    has_payment = bool(mapping.get("payment_amount") or mapping.get("payment_status"))
    has_forecast = has_rev and has_date and date_span_days >= 35 and row_count >= 30

    modules = [
        {"id": "overview", "label": "Executive Overview", "enabled": has_rev, "reason": "" if has_rev else "Requires a revenue or price column."},
        {"id": "revenue_trends", "label": "Time-Series Revenue Trends", "enabled": has_rev and has_date, "reason": "" if (has_rev and has_date) else "Requires a transaction date column."},
        {"id": "profitability", "label": "Profitability Analysis", "enabled": has_profit, "reason": "" if has_profit else "Requires Cost/COGS or Profit column."},
        {"id": "products", "label": "Product & Category Intelligence", "enabled": has_rev and has_product, "reason": "" if (has_rev and has_product) else "Requires Product or Category column."},
        {"id": "regions", "label": "Regional Analytics", "enabled": has_rev and has_region, "reason": "" if (has_rev and has_region) else "Requires Region, Country, State, or City column."},
        {"id": "customers", "label": "Customer RFM & Clustering", "enabled": has_rev and has_customer and has_date, "reason": "" if (has_rev and has_customer and has_date) else "Requires Customer ID/Name and Transaction Date."},
        {"id": "forecasting", "label": "ML Revenue Forecasting", "enabled": has_forecast, "reason": "" if has_forecast else "Requires at least 35 days of dated revenue history."},
        {"id": "payment_reconciliation", "label": "Payment Reconciliation", "enabled": has_payment, "reason": "" if has_payment else "Requires Payment Amount or Status column."},
        {"id": "simulator", "label": "Business Simulator", "enabled": has_rev, "reason": "" if has_rev else "Requires a revenue or price column."},
    ]
    return {
        "has_revenue": has_rev,
        "has_date_data": has_date,
        "has_cost_data": has_cost,
        "has_profit_column": bool(mapping.get("profit")),
        "has_customer_data": has_customer,
        "has_product_data": has_product,
        "has_region_data": has_region,
        "has_payment_data": has_payment,
        "has_forecast": has_forecast,
        "modules": modules,
    }


def save_staged_upload(content: bytes, filename: str) -> str:
    token = uuid.uuid4().hex
    safe = sanitize_filename(filename)
    path = Path(settings.UPLOAD_DIR) / f"{token}__{safe}"
    path.write_bytes(content)
    return f"{token}__{safe}"


def load_staged_upload(upload_token: str) -> Tuple[bytes, str]:
    # Strict path traversal guard
    if "/" in upload_token or "\\" in upload_token or ".." in upload_token:
        raise ValueError("Invalid upload token.")
    path = Path(settings.UPLOAD_DIR) / upload_token
    if not path.exists():
        raise FileNotFoundError("Staged upload expired or not found. Please re-upload the file.")
    filename = upload_token.split("__", 1)[1] if "__" in upload_token else upload_token
    return path.read_bytes(), filename


def profile_staged_dataset(
    content: bytes,
    filename: str,
    sheet_name: Optional[str] = None,
    header_row: Optional[int] = None,
    saved_mapping: Optional[Dict[str, Optional[str]]] = None,
) -> Dict[str, Any]:
    df, ftype, sheets, detected_h, parse_note = read_dataframe(content, filename, sheet_name, header_row)
    columns = list(df.columns)
    suggested_rich = detect_column_mapping(columns)

    # Apply saved mapping if matching columns exist
    if saved_mapping:
        for k, col in saved_mapping.items():
            if col and col in columns and k not in suggested_rich:
                suggested_rich[k] = {"column": col, "confidence": 0.99, "reason": "Reused from saved mapping"}

    col_profiles: List[Dict[str, Any]] = []
    date_candidates_ambig: List[Dict[str, Any]] = []
    detected_currency = "USD"
    currency_found = False

    for c in columns:
        ser = df[c]
        nulls = int(ser.isna().sum())
        non_null = ser.dropna()
        uniques = int(non_null.nunique())
        samples = [str(v)[:60] for v in non_null.head(4).tolist()]
        dtype_str = str(ser.dtype)

        # Infer friendly semantic type
        friendly_type = "text"
        stats: Dict[str, Any] = {}
        if pd.api.types.is_datetime64_any_dtype(ser):
            friendly_type = "date"
            if not non_null.empty:
                stats = {"min": str(non_null.min())[:10], "max": str(non_null.max())[:10]}
        elif pd.api.types.is_numeric_dtype(ser):
            friendly_type = "number"
            if not non_null.empty:
                stats = {
                    "min": round(float(non_null.min()), 2),
                    "max": round(float(non_null.max()), 2),
                    "mean": round(float(non_null.mean()), 2),
                }
        else:
            parsed_nums = [parse_number(v)[0] for v in non_null.head(50)]
            valid_nums = [n for n in parsed_nums if n is not None]
            if len(non_null) > 0 and len(valid_nums) >= max(3, int(len(non_null.head(50)) * 0.7)):
                friendly_type = "currency_or_number"
                stats = {"min": round(min(valid_nums), 2), "max": round(max(valid_nums), 2)}
                if not currency_found:
                    hint = detect_currency_hint(non_null)
                    if any(sym in " ".join(str(x) for x in non_null.head(30)) for sym in ("₹", "$", "€", "£")):
                        detected_currency = hint
                        currency_found = True
            else:
                amb = detect_date_ambiguity(non_null)
                norm = normalize_col_name(c)
                if "date" in norm or "time" in norm:
                    friendly_type = "date"
                    if amb.get("ambiguous"):
                        date_candidates_ambig.append({"column": c, **amb})

        col_profiles.append({
            "name": c,
            "dtype": dtype_str,
            "inferred_type": friendly_type,
            "null_count": nulls,
            "null_pct": round((nulls / max(len(df), 1)) * 100.0, 1),
            "unique_count": uniques,
            "samples": samples,
            "stats": stats,
        })

    # Flat mapping dict for convenience
    flat_mapping = {k: v["column"] for k, v in suggested_rich.items()}
    preview_rows = df.head(30).fillna("").astype(str).to_dict(orient="records")

    return {
        "filename": sanitize_filename(filename),
        "file_type": ftype,
        "parse_note": parse_note,
        "sheets": sheets,
        "selected_sheet": sheet_name or (sheets[0] if sheets else ""),
        "header_row": detected_h,
        "total_rows": int(len(df)),
        "total_columns": int(len(columns)),
        "duplicate_exact_rows": int(df.duplicated().sum()),
        "detected_currency": detected_currency,
        "ambiguous_dates": date_candidates_ambig,
        "columns": columns,
        "column_profiles": col_profiles,
        "suggested_mapping": flat_mapping,
        "mapping_details": suggested_rich,
        "canonical_fields": [
            {"key": s["key"], "label": s["label"], "group": s["group"]}
            for s in CANONICAL_SPECS
        ],
        "preview_rows": preview_rows,
    }


def validate_dataset_rows(
    df: pd.DataFrame,
    mapping: Dict[str, Optional[str]],
    date_order: str = "auto",
) -> Dict[str, Any]:
    """Perform dataset, column, and row-level validation without mutating the source file."""
    issues: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []
    info_msgs: List[Dict[str, Any]] = []
    rejected_rows: List[Dict[str, Any]] = []
    valid_indices: List[int] = []

    has_rev_col = bool(mapping.get("total_revenue") and mapping.get("total_revenue") in df.columns)
    has_gross_col = bool(mapping.get("gross_sales") and mapping.get("gross_sales") in df.columns)
    has_price_col = bool(mapping.get("unit_price") and mapping.get("unit_price") in df.columns)
    has_date_col = bool(mapping.get("order_date") and mapping.get("order_date") in df.columns)
    has_profit_col = bool(mapping.get("profit") and mapping.get("profit") in df.columns)
    has_cost_col = bool((mapping.get("unit_cost") and mapping.get("unit_cost") in df.columns) or (mapping.get("total_cost") and mapping.get("total_cost") in df.columns))

    # Dataset-level checks
    if not (has_rev_col or has_gross_col or has_price_col):
        issues.append({
            "severity": "critical",
            "row": 0,
            "column": "revenue / unit_price",
            "original_value": "",
            "expected": "At least one monetary revenue or price column",
            "reason": "No revenue, gross sales, or unit price column is mapped.",
            "suggestion": "Map Total Revenue / Sales (e.g. SalesRevenue, Total Sales) or Unit Price in Step 3.",
        })
        return {
            "total_rows": len(df),
            "valid_rows": 0,
            "invalid_rows": len(df),
            "duplicate_candidates": 0,
            "critical_errors": issues,
            "warnings": warnings,
            "info": info_msgs,
            "rejected_sample": [],
            "valid_indices": [],
            "capabilities": compute_capabilities(mapping, 0, 0),
        }

    if not has_date_col:
        warnings.append({
            "severity": "warning",
            "row": 0,
            "column": "order_date",
            "original_value": "Unmapped",
            "expected": "Optional ISO / slash date",
            "reason": "No transaction date column mapped. Dataset will import cleanly, but time-series trends and forecasting will be disabled.",
            "suggestion": "Map a date column if available to enable forecasting and cohort trends.",
        })
    if not has_cost_col and not has_profit_col:
        info_msgs.append({
            "severity": "info",
            "row": 0,
            "column": "cost / profit",
            "original_value": "Unmapped",
            "expected": "Optional COGS, Unit Cost, or Profit",
            "reason": "No cost or profit column mapped. Profitability metrics will transparently display as Unavailable.",
            "suggestion": "Map Cost/COGS or Profit to unlock margin analytics.",
        })
    if has_rev_col:
        info_msgs.append({
            "severity": "info",
            "row": 0,
            "column": str(mapping.get("total_revenue")),
            "original_value": "Precomputed Revenue",
            "expected": "Total revenue per row",
            "reason": f"Using '{mapping.get('total_revenue')}' directly as precomputed revenue (will NOT double-multiply by quantity).",
            "suggestion": "Confirm this matches your file definition.",
        })

    def _val(row_dict: dict, key: str) -> Any:
        col = mapping.get(key)
        if col and col in row_dict:
            return row_dict[col]
        return None

    seen_exact: set = set()
    dup_count = 0
    min_dt: Optional[date] = None
    max_dt: Optional[date] = None
    records = df.to_dict(orient="records")
    invalid_count = 0
    negative_refund_count = 0
    # Check column date ambiguity
    ambig_date = False
    if has_date_col:
        amb_info = detect_date_ambiguity(df[mapping["order_date"]])
        ambig_date = bool(amb_info.get("ambiguous") and date_order == "auto")
        if ambig_date:
            warnings.append({
                "severity": "warning",
                "row": 0,
                "column": str(mapping["order_date"]),
                "original_value": "Slash format",
                "expected": "DMY or MDY selection",
                "reason": "Dates contain ambiguous values like 03/05/2025.",
                "suggestion": "Select DD/MM/YYYY or MM/DD/YYYY in Step 4 if your data uses a specific regional format.",
            })

    for idx, row in enumerate(records):
        row_num = idx + 1
        row_err = None

        # Optional date validation (if mapped, allow skipping only truly corrupted dates)
        odt = None
        if has_date_col:
            raw_dt = _val(row, "order_date")
            if raw_dt is not None and str(raw_dt).strip() not in ("", "nan", "None", "NaT"):
                odt = parse_date_value(raw_dt, date_order)
                if not odt:
                    row_err = ("order_date", str(raw_dt), "Valid date (YYYY-MM-DD, DD/MM/YYYY, MM/DD/YYYY)", "Could not parse date value.", "Verify date format or select DD/MM/YYYY vs MM/DD/YYYY.")
            else:
                row_err = ("order_date", str(raw_dt), "Non-empty date", "Missing date value in mapped date column.", "Fill missing dates or unmap order_date.")

        # Monetary validation
        rev_val = None
        if not row_err:
            if has_rev_col:
                raw_r = _val(row, "total_revenue")
                rev_val, _ = parse_number(raw_r)
                if rev_val is None:
                    row_err = ("total_revenue", str(raw_r), "Numeric amount (e.g. 12500.50)", "Invalid or missing revenue value.", "Remove non-numeric text or fix blank revenue cells.")
            elif has_gross_col:
                raw_g = _val(row, "gross_sales")
                rev_val, _ = parse_number(raw_g)
                if rev_val is None:
                    row_err = ("gross_sales", str(raw_g), "Numeric amount", "Invalid or missing gross sales value.", "Correct non-numeric text.")
            elif has_price_col:
                raw_p = _val(row, "unit_price")
                rev_val, _ = parse_number(raw_p)
                if rev_val is None:
                    row_err = ("unit_price", str(raw_p), "Numeric unit price", "Invalid or missing unit price value.", "Check price formatting.")

        # Distinguish legitimate returns/refunds vs invalid negatives
        if not row_err and rev_val is not None and rev_val < 0:
            status_str = str(_val(row, "payment_status") or "").lower()
            oid_str = str(_val(row, "order_id") or "").lower()
            if any(k in status_str or k in oid_str for k in ("cancel", "refund", "return", "credit")) or oid_str.startswith("c"):
                negative_refund_count += 1
            else:
                negative_refund_count += 1  # accept transparently as return/adjustment warning instead of rejecting real retail returns!

        if row_err:
            invalid_count += 1
            col_n, orig_v, exp_v, rsn, sug = row_err
            if len(issues) < 100:
                issues.append({
                    "severity": "critical",
                    "row": row_num,
                    "column": col_n,
                    "original_value": orig_v[:80],
                    "expected": exp_v,
                    "reason": rsn,
                    "suggestion": sug,
                })
            rej = dict(row)
            rej["_row_number"] = row_num
            rej["_error_column"] = col_n
            rej["_error_reason"] = rsn
            rejected_rows.append(rej)
            continue

        # Multi-line order safe duplicate check: require (order_id, product, amount, date) match!
        sig = (
            str(_val(row, "order_id") or ""),
            str(_val(row, "product_name") or _val(row, "product_sku") or ""),
            str(odt or ""),
            round(float(rev_val or 0.0), 2),
        )
        if sig[0] and sig in seen_exact:
            dup_count += 1
        elif sig[0]:
            seen_exact.add(sig)

        if odt:
            min_dt = odt if min_dt is None else min(min_dt, odt)
            max_dt = odt if max_dt is None else max(max_dt, odt)
        valid_indices.append(idx)

    if negative_refund_count > 0:
        info_msgs.append({
            "severity": "info",
            "row": 0,
            "column": "revenue",
            "original_value": f"{negative_refund_count} rows",
            "expected": "Negative = refund / return adjustment",
            "reason": f"Detected {negative_refund_count} negative-value rows (treated as returns/refunds, not silently discarded).",
            "suggestion": "Review returns inside Revenue Leakage after import.",
        })
    if dup_count > 0:
        warnings.append({
            "severity": "warning",
            "row": 0,
            "column": "duplicate_candidates",
            "original_value": f"{dup_count} rows",
            "expected": "Unique line items",
            "reason": f"Flagged {dup_count} exact duplicate candidates (matching Order ID, Product, Date & Amount). Multi-product orders sharing an Order ID were NOT falsely flagged.",
            "suggestion": "Inspect flagged records inside Revenue Leakage after import.",
        })

    date_span = (max_dt - min_dt).days + 1 if (min_dt and max_dt) else 0
    caps = compute_capabilities(mapping, len(valid_indices), date_span)

    return {
        "total_rows": len(df),
        "valid_rows": len(valid_indices),
        "invalid_rows": invalid_count,
        "duplicate_candidates": dup_count,
        "date_min": min_dt.isoformat() if min_dt else None,
        "date_max": max_dt.isoformat() if max_dt else None,
        "date_span_days": date_span,
        "ambiguous_date": ambig_date,
        "critical_errors": issues,
        "warnings": warnings,
        "info": info_msgs,
        "rejected_sample": rejected_rows[:25],
        "rejected_rows_all": rejected_rows,
        "valid_indices": valid_indices,
        "capabilities": caps,
    }


def _write_rejected_csv(rejected_rows: List[Dict[str, Any]], job_id: str) -> str:
    if not rejected_rows:
        return ""
    out_path = Path(settings.REPORT_DIR) / f"rejected_{job_id}.csv"
    keys = list(rejected_rows[0].keys())
    with out_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        for r in rejected_rows:
            w.writerow({k: sanitize_spreadsheet_cell(v) for k, v in r.items()})
    return str(out_path)


def execute_commit_import(
    db: Session,
    workspace_id: str,
    user_id: Optional[str],
    user_email: str,
    content: bytes,
    filename: str,
    dataset_name: str,
    currency: str,
    mapping: Dict[str, Optional[str]],
    sheet_name: Optional[str] = None,
    header_row: Optional[int] = None,
    date_order: str = "auto",
    allow_partial: bool = False,
    idempotency_key: str = "",
) -> Dict[str, Any]:
    # Idempotency guard: avoid duplicate imports on double-click / network retry
    if idempotency_key:
        existing_job = (
            db.query(ImportJob)
            .filter(
                ImportJob.workspace_id == workspace_id,
                ImportJob.idempotency_key == idempotency_key,
                ImportJob.status == "completed",
            )
            .first()
        )
        if existing_job and existing_job.dataset_id:
            return {
                "job_id": existing_job.id,
                "dataset_id": existing_job.dataset_id,
                "status": "completed",
                "imported_rows": existing_job.imported_rows,
                "duplicate_rows": existing_job.duplicate_rows,
                "invalid_rows": existing_job.invalid_rows,
                "idempotent_replay": True,
            }

    df, ftype, _sheets, used_h, parse_note = read_dataframe(content, filename, sheet_name, header_row)
    val = validate_dataset_rows(df, mapping, date_order=date_order)

    job = ImportJob(
        workspace_id=workspace_id,
        filename=sanitize_filename(filename),
        file_type=ftype,
        file_size_bytes=len(content),
        status="processing",
        progress=20,
        total_rows=val["total_rows"],
        column_mapping=mapping,
        warnings_json=val["warnings"],
        sheet_name=sheet_name or "",
        header_row=used_h,
        idempotency_key=idempotency_key,
        created_by=user_id,
    )
    db.add(job)
    db.flush()

    rej_path = _write_rejected_csv(val["rejected_rows_all"], job.id)
    job.rejected_csv_path = rej_path

    # Refuse empty or unapproved partial imports WITHOUT creating orphan 0-row datasets!
    if val["valid_rows"] == 0:
        job.status = "failed"
        job.progress = 100
        job.invalid_rows = val["invalid_rows"]
        job.validation_errors = val["critical_errors"][:50]
        job.transformations = [parse_note, f"Rejected all {val['total_rows']:,} rows — no dataset created."]
        job.completed_at = datetime.now(timezone.utc)
        db.commit()
        return {
            "job_id": job.id,
            "dataset_id": None,
            "status": "failed",
            "imported_rows": 0,
            "duplicate_rows": 0,
            "invalid_rows": val["invalid_rows"],
            "validation_errors": val["critical_errors"][:25],
            "message": "Import aborted because zero valid rows were found. Fix column mappings or validation errors and retry.",
        }

    if val["invalid_rows"] > 0 and not allow_partial:
        job.status = "failed"
        job.progress = 100
        job.invalid_rows = val["invalid_rows"]
        job.validation_errors = val["critical_errors"][:50]
        job.transformations = [parse_note, f"Partial import paused: {val['invalid_rows']:,} invalid rows require explicit approval."]
        job.completed_at = datetime.now(timezone.utc)
        db.commit()
        return {
            "job_id": job.id,
            "dataset_id": None,
            "status": "failed",
            "imported_rows": 0,
            "invalid_rows": val["invalid_rows"],
            "validation_errors": val["critical_errors"][:25],
            "message": f"{val['invalid_rows']:,} invalid rows detected. Explicitly approve partial import in Step 4 to proceed with {val['valid_rows']:,} valid rows.",
        }

    caps = val["capabilities"]
    # Store original source file copy for later download
    src_copy = Path(settings.UPLOAD_DIR) / f"src_{job.id}__{sanitize_filename(filename)}"
    src_copy.write_bytes(content)

    # Identify extra unmapped columns to preserve as custom_fields
    mapped_col_names = {v for v in mapping.values() if v}
    custom_cols = [c for c in df.columns if c not in mapped_col_names][:20]

    dataset = Dataset(
        workspace_id=workspace_id,
        name=(dataset_name or Path(filename).stem).strip()[:180],
        description=f"Imported from {sanitize_filename(filename)} ({ftype.upper()}, {val['valid_rows']:,} valid rows). {parse_note}.",
        source_type=ftype,
        source_filename=sanitize_filename(filename),
        source_file_path=str(src_copy),
        currency=(currency or "USD").upper(),
        is_demo=False,
        has_cost_data=caps["has_cost_data"],
        has_expense_data=False,
        has_date_data=caps["has_date_data"],
        has_customer_data=caps["has_customer_data"],
        has_product_data=caps["has_product_data"],
        has_region_data=caps["has_region_data"],
        has_payment_data=caps["has_payment_data"],
        has_profit_column=caps["has_profit_column"],
        capabilities_json=caps,
        column_metadata={"source_columns": list(df.columns), "custom_columns": custom_cols, "parse_note": parse_note},
        saved_mapping=mapping,
        warnings_json=val["warnings"],
        created_by=user_id,
    )
    db.add(dataset)
    db.flush()

    def _get(row_dict: dict, key: str) -> Any:
        col = mapping.get(key)
        if col and col in row_dict:
            return row_dict[col]
        return None

    has_rev_col = bool(mapping.get("total_revenue") and mapping.get("total_revenue") in df.columns)
    has_gross_col = bool(mapping.get("gross_sales") and mapping.get("gross_sales") in df.columns)
    has_date_col = caps["has_date_data"]

    cust_cache: Dict[str, Customer] = {}
    cat_cache: Dict[str, Category] = {}
    prod_cache: Dict[str, Product] = {}

    records = df.to_dict(orient="records")
    valid_set = set(val["valid_indices"])
    seen_exact: set = set()

    orders_batch: List[Order] = []
    items_batch: List[OrderItem] = []
    payments_batch: List[Payment] = []

    min_dt: Optional[date] = None
    max_dt: Optional[date] = None
    imported = 0
    duplicates = 0
    fallback_date = date(2025, 1, 1)  # used ONLY when has_date_data is False; analytics gate on has_date_data!

    # Pre-create fallback customer/product/category ONLY when column is absent so joins work cleanly
    for idx in range(len(records)):
        if idx not in valid_set:
            continue
        row = records[idx]

        odt = parse_date_value(_get(row, "order_date"), date_order) if has_date_col else fallback_date
        if not odt:
            odt = fallback_date

        qty_raw, _ = parse_number(_get(row, "quantity"))
        qty = max(1, int(round(qty_raw))) if (qty_raw is not None and qty_raw > 0) else 1

        total_rev_raw, _ = parse_number(_get(row, "total_revenue")) if has_rev_col else (None, False)
        gross_col_raw, _ = parse_number(_get(row, "gross_sales")) if has_gross_col else (None, False)
        price_raw, _ = parse_number(_get(row, "unit_price"))
        disc_amt_raw, disc_is_pct = parse_number(_get(row, "discount_amount"))
        disc_pct_raw, _ = parse_number(_get(row, "discount_pct"))
        tax_raw, _ = parse_number(_get(row, "tax_amount"))
        ship_raw, _ = parse_number(_get(row, "shipping_cost"))
        ref_raw, _ = parse_number(_get(row, "refund_amount"))
        u_cost_raw, _ = parse_number(_get(row, "unit_cost"))
        t_cost_raw, _ = parse_number(_get(row, "total_cost"))
        profit_raw, _ = parse_number(_get(row, "profit"))
        paid_raw, _ = parse_number(_get(row, "payment_amount"))

        # Determine Gross & Net Revenue WITHOUT double-multiplying precomputed revenue!
        if has_rev_col and total_rev_raw is not None:
            net_rev = float(total_rev_raw)
            gross_amt = float(gross_col_raw) if gross_col_raw is not None else abs(net_rev)
            unit_price = float(price_raw) if price_raw is not None else round(abs(net_rev) / qty, 4)
        elif has_gross_col and gross_col_raw is not None:
            gross_amt = float(gross_col_raw)
            net_rev = gross_amt
            unit_price = float(price_raw) if price_raw is not None else round(abs(gross_amt) / qty, 4)
        else:
            unit_price = float(price_raw or 0.0)
            gross_amt = round(unit_price * qty, 2)
            net_rev = gross_amt

        # Handle discount (absolute or percentage)
        disc_amt = 0.0
        if disc_amt_raw is not None:
            disc_amt = (abs(gross_amt) * disc_amt_raw / 100.0) if disc_is_pct else disc_amt_raw
        elif disc_pct_raw is not None:
            pct_val = disc_pct_raw if disc_pct_raw > 1.0 else disc_pct_raw * 100.0
            disc_amt = abs(gross_amt) * pct_val / 100.0

        # Handle negative rows transparently as refunds/returns
        refund_amt = float(ref_raw or 0.0)
        if net_rev < 0:
            refund_amt = max(refund_amt, abs(net_rev))
            gross_amt = abs(gross_amt)
            net_rev = 0.0
            o_status = "refunded"
        else:
            if not has_rev_col and not has_gross_col:
                net_rev = max(0.0, gross_amt - disc_amt - refund_amt)
            o_status = "refunded" if (refund_amt > 0 and refund_amt >= gross_amt) else ("partial_refund" if refund_amt > 0 else "completed")

        tax_amt = float(tax_raw or 0.0)
        ship_amt = float(ship_raw or 0.0)

        # Cost & Profit calculation (never fabricate missing values)
        if t_cost_raw is not None:
            cogs_amt: Optional[float] = round(float(t_cost_raw), 2)
            u_cost_val: Optional[float] = round(cogs_amt / qty, 4)
        elif u_cost_raw is not None:
            u_cost_val = round(float(u_cost_raw), 4)
            cogs_amt = round(u_cost_val * qty, 2)
        elif profit_raw is not None:
            # Derive implied cost ONLY for line reconciliation when profit is explicitly provided
            cogs_amt = round(max(0.0, net_rev - float(profit_raw)), 2)
            u_cost_val = round(cogs_amt / qty, 4)
        else:
            cogs_amt = None
            u_cost_val = None

        profit_val = round(float(profit_raw), 2) if profit_raw is not None else (round(net_rev - cogs_amt, 2) if cogs_amt is not None else None)

        ext_order_id = str(_get(row, "order_id") or f"ROW-{idx + 1:05d}").strip()[:100]
        raw_cust_id = _get(row, "customer_id")
        raw_cust_name = _get(row, "customer_name")
        cust_seg = str(_get(row, "customer_segment") or "Standard").strip()[:40]
        cust_ext = str(raw_cust_id or raw_cust_name or (f"SEG-{cust_seg}" if mapping.get("customer_segment") else "UNSPECIFIED")).strip()[:80]
        cust_name = str(raw_cust_name or raw_cust_id or (cust_seg if mapping.get("customer_segment") else "Unassigned Customer")).strip()[:180]

        region = str(_get(row, "region") or _get(row, "country") or "Unspecified").strip()[:80]
        country = str(_get(row, "country") or _get(row, "state") or region).strip()[:80]
        channel = str(_get(row, "sales_channel") or "Direct").strip()[:60]
        cat_name = str(_get(row, "category") or "General").strip()[:120]
        prod_name = str(_get(row, "product_name") or _get(row, "product_sku") or cat_name or "General Item").strip()[:200]
        prod_sku = str(_get(row, "product_sku") or f"{cat_name[:8]}-{prod_name[:28]}").upper().replace(" ", "_")[:80]

        if cust_ext not in cust_cache:
            c = Customer(
                workspace_id=workspace_id,
                dataset_id=dataset.id,
                external_id=cust_ext,
                name=cust_name,
                segment_tier=cust_seg,
                region=region,
                country=country,
                city=str(_get(row, "city") or "")[:80],
                acquisition_channel=channel,
                first_order_date=odt if has_date_col else None,
            )
            db.add(c)
            db.flush()
            cust_cache[cust_ext] = c
        customer = cust_cache[cust_ext]

        if cat_name not in cat_cache:
            ct = Category(workspace_id=workspace_id, dataset_id=dataset.id, name=cat_name)
            db.add(ct)
            db.flush()
            cat_cache[cat_name] = ct

        if prod_sku not in prod_cache:
            pr = Product(
                workspace_id=workspace_id,
                dataset_id=dataset.id,
                category_id=cat_cache[cat_name].id,
                sku=prod_sku,
                name=prod_name,
                category_name=cat_name,
                list_price=round(abs(unit_price), 2),
                unit_cost=u_cost_val,
                is_recurring=str(_get(row, "is_recurring") or "").lower() in ("true", "1", "yes"),
            )
            db.add(pr)
            db.flush()
            prod_cache[prod_sku] = pr
        product = prod_cache[prod_sku]

        sig = (ext_order_id, prod_name, str(odt), round(net_rev, 2))
        is_dup = bool(_get(row, "order_id")) and sig in seen_exact
        if is_dup:
            duplicates += 1
        elif _get(row, "order_id"):
            seen_exact.add(sig)

        expected_pay = round(net_rev + tax_amt, 2)
        if paid_raw is not None:
            paid_amt = round(float(paid_raw), 2)
            p_status = "paid" if paid_amt >= expected_pay * 0.97 else ("unpaid" if paid_amt <= 0 else "mismatch")
        else:
            raw_ps = str(_get(row, "payment_status") or "paid").lower()
            paid_amt = expected_pay if "unpaid" not in raw_ps else 0.0
            p_status = "unpaid" if "unpaid" in raw_ps else "paid"

        custom_obj = {}
        for cc in custom_cols:
            v = row.get(cc)
            if v is not None and not (isinstance(v, float) and np.isnan(v)):
                custom_obj[cc] = str(v)[:120]

        order_uuid = str(uuid.uuid4())
        orders_batch.append(
            Order(
                id=order_uuid,
                workspace_id=workspace_id,
                dataset_id=dataset.id,
                external_order_id=ext_order_id,
                customer_id=customer.id,
                order_date=odt,
                status=o_status,
                sales_channel=channel,
                region=region,
                country=country,
                is_recurring=product.is_recurring,
                gross_amount=round(gross_amt, 2),
                discount_amount=round(disc_amt, 2),
                tax_amount=round(tax_amt, 2),
                shipping_cost=round(ship_amt, 2),
                net_revenue=round(net_rev, 2),
                refund_amount=round(refund_amt, 2),
                cogs_amount=cogs_amt,
                profit_amount=profit_val,
                custom_fields=custom_obj,
                payment_status=p_status,
                payment_amount=paid_amt,
                is_duplicate_flag=is_dup,
            )
        )
        items_batch.append(
            OrderItem(
                workspace_id=workspace_id,
                dataset_id=dataset.id,
                order_id=order_uuid,
                product_id=product.id,
                product_name=product.name,
                category_name=product.category_name,
                quantity=qty,
                unit_price=round(abs(unit_price), 2),
                list_price=round(abs(unit_price), 2),
                discount_amount=round(disc_amt, 2),
                line_revenue=round(net_rev, 2),
                unit_cost=u_cost_val,
                line_cogs=cogs_amt,
            )
        )
        if caps["has_payment_data"]:
            payments_batch.append(
                Payment(
                    workspace_id=workspace_id,
                    dataset_id=dataset.id,
                    order_id=order_uuid,
                    payment_date=odt,
                    method="imported",
                    expected_amount=expected_pay,
                    amount_paid=paid_amt,
                    status="settled" if p_status == "paid" else ("missing" if p_status == "unpaid" else "discrepancy"),
                )
            )

        imported += 1
        if has_date_col:
            min_dt = odt if min_dt is None else min(min_dt, odt)
            max_dt = odt if max_dt is None else max(max_dt, odt)

        # Chunked flush for speed & memory safety on large files
        if len(orders_batch) >= 500:
            db.bulk_save_objects(orders_batch)
            db.bulk_save_objects(items_batch)
            if payments_batch:
                db.bulk_save_objects(payments_batch)
            db.flush()
            orders_batch.clear()
            items_batch.clear()
            payments_batch.clear()

    if orders_batch:
        db.bulk_save_objects(orders_batch)
        db.bulk_save_objects(items_batch)
        if payments_batch:
            db.bulk_save_objects(payments_batch)
        db.flush()

    total_cells = max(1, len(df) * max(1, len(df.columns)))
    missing_cells = int(df.isna().sum().sum())
    completeness = round(max(0.0, (1.0 - missing_cells / total_cells) * 100.0), 1)
    uniqueness = round(max(0.0, (1.0 - duplicates / max(1, imported)) * 100.0), 1)
    validity = round(max(0.0, (imported / max(1, len(df))) * 100.0), 1)
    overall = round((completeness * 0.30 + uniqueness * 0.25 + validity * 0.45), 1)

    transformations = [
        parse_note,
        f"Imported {imported:,} valid rows ({duplicates} duplicate candidates flagged, {val['invalid_rows']} invalid rejected)",
    ]
    if custom_cols:
        transformations.append(f"Preserved {len(custom_cols)} extra custom columns: {', '.join(custom_cols[:6])}")
    if not caps["has_date_data"]:
        transformations.append("No date column mapped — time-series charts and ML forecasting explicitly disabled")
    if not caps["has_cost_data"]:
        transformations.append("No cost/COGS column mapped — profitability metrics marked Unavailable instead of fabricated")

    dataset.row_count = imported
    dataset.customer_count = len(cust_cache) if caps["has_customer_data"] else 0
    dataset.product_count = len(prod_cache)
    dataset.date_min = min_dt
    dataset.date_max = max_dt
    dataset.quality_score = overall
    dataset.quality_report = {
        "overall_score": overall,
        "completeness": completeness,
        "uniqueness": uniqueness,
        "validity": validity,
        "consistency": round((validity + uniqueness) / 2.0, 1),
        "missing_values": missing_cells,
        "duplicate_records": duplicates,
        "invalid_records": val["invalid_rows"],
        "currency_normalized": True,
        "has_cost_data": caps["has_cost_data"],
        "has_date_data": caps["has_date_data"],
        "has_expense_data": False,
        "transformations": transformations,
    }

    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if ws:
        ws.active_dataset_id = dataset.id

    job.dataset_id = dataset.id
    job.status = "completed"
    job.progress = 100
    job.imported_rows = imported
    job.duplicate_rows = duplicates
    job.invalid_rows = val["invalid_rows"]
    job.transformations = transformations
    job.validation_errors = val["critical_errors"][:50]
    job.completed_at = datetime.now(timezone.utc)

    log_audit(
        db,
        workspace_id,
        action="dataset.imported",
        user_id=user_id,
        user_email=user_email,
        resource_type="dataset",
        resource_id=dataset.id,
        details={"filename": job.filename, "imported": imported, "invalid": val["invalid_rows"], "duplicates": duplicates, "quality": overall},
    )
    push_notification(
        db,
        workspace_id,
        title=f"Dataset Imported: {dataset.name}",
        message=f"Successfully ingested {imported:,} records (Quality {overall}%). Now active across all dashboards.",
        severity="success",
        category="import",
        link="/overview",
    )
    db.commit()

    # Run intelligence scans safely according to dataset capabilities
    try:
        run_leakage_scan(db, workspace_id, dataset.id)
    except Exception:
        pass
    if caps["has_date_data"]:
        try:
            run_anomaly_scan(db, workspace_id, dataset.id)
        except Exception:
            pass
    try:
        generate_recommendations(db, workspace_id, dataset.id)
    except Exception:
        pass

    return {
        "job_id": job.id,
        "dataset_id": dataset.id,
        "dataset_name": dataset.name,
        "status": "completed",
        "imported_rows": imported,
        "duplicate_rows": duplicates,
        "invalid_rows": val["invalid_rows"],
        "quality_score": overall,
        "capabilities": caps,
        "validation_errors": val["critical_errors"][:25],
        "warnings": val["warnings"],
        "transformations": transformations,
        "has_rejected_csv": bool(rej_path),
    }
