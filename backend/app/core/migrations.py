from __future__ import annotations

import logging

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

logger = logging.getLogger("revenueiq.migrations")

ADDITIVE_COLUMNS = {
    "datasets": [
        ("has_date_data", "BOOLEAN DEFAULT TRUE"),
        ("has_customer_data", "BOOLEAN DEFAULT TRUE"),
        ("has_product_data", "BOOLEAN DEFAULT TRUE"),
        ("has_region_data", "BOOLEAN DEFAULT TRUE"),
        ("has_payment_data", "BOOLEAN DEFAULT TRUE"),
        ("has_profit_column", "BOOLEAN DEFAULT FALSE"),
        ("source_filename", "VARCHAR(255) DEFAULT ''"),
        ("source_file_path", "VARCHAR(400) DEFAULT ''"),
        ("capabilities_json", "JSON DEFAULT '{}'"),
        ("column_metadata", "JSON DEFAULT '{}'"),
        ("saved_mapping", "JSON DEFAULT '{}'"),
        ("warnings_json", "JSON DEFAULT '[]'"),
    ],
    "import_jobs": [
        ("warnings_json", "JSON DEFAULT '[]'"),
        ("rejected_csv_path", "VARCHAR(400) DEFAULT ''"),
        ("sheet_name", "VARCHAR(120) DEFAULT ''"),
        ("header_row", "INTEGER DEFAULT 0"),
        ("idempotency_key", "VARCHAR(120) DEFAULT ''"),
    ],
    "orders": [
        ("profit_amount", "FLOAT"),
        ("custom_fields", "JSON DEFAULT '{}'"),
    ],
    "users": [
        ("email_verified", "BOOLEAN DEFAULT FALSE"),
        ("token_version", "INTEGER DEFAULT 1"),
        ("timezone", "VARCHAR(64) DEFAULT 'Asia/Kolkata'"),
        ("language", "VARCHAR(8) DEFAULT 'en'"),
    ],
    "user_preferences": [
        ("ui_mode", "VARCHAR(16) DEFAULT 'simple'"),
        ("language", "VARCHAR(8) DEFAULT 'en'"),
        ("date_format", "VARCHAR(16) DEFAULT 'DD/MM/YYYY'"),
        ("financial_year_mode", "VARCHAR(20) DEFAULT 'india_apr_mar'"),
        ("onboarding_completed", "BOOLEAN DEFAULT FALSE"),
    ],
}


def ensure_additive_schema(engine: Engine) -> None:
    """Safely add new nullable/defaulted columns to existing tables without losing user data."""
    insp = inspect(engine)
    existing_tables = set(insp.get_table_names())
    is_sqlite = engine.dialect.name == "sqlite"

    with engine.begin() as conn:
        for table_name, cols in ADDITIVE_COLUMNS.items():
            if table_name not in existing_tables:
                continue
            existing_cols = {c["name"] for c in insp.get_columns(table_name)}
            for col_name, col_def in cols:
                if col_name in existing_cols:
                    continue
                ddl = f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_def}"
                if is_sqlite:
                    ddl = ddl.replace("DEFAULT TRUE", "DEFAULT 1").replace("DEFAULT FALSE", "DEFAULT 0")
                try:
                    conn.execute(text(ddl))
                    logger.info("Added column %s.%s", table_name, col_name)
                except Exception as exc:
                    logger.warning("Skipping column %s.%s: %s", table_name, col_name, exc)
