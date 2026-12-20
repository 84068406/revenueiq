from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Role(Base):
    __tablename__ = "roles"

    id = Column(String(36), primary_key=True, default=_uuid)
    name = Column(String(32), unique=True, nullable=False, index=True)
    description = Column(String(255), default="")
    permissions = Column(JSON, default=list)


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=_uuid)
    email = Column(String(255), unique=True, nullable=False, index=True)
    full_name = Column(String(160), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    job_title = Column(String(120), default="Executive")
    avatar_initials = Column(String(4), default="RQ")
    is_active = Column(Boolean, default=True, nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False)
    email_verified = Column(Boolean, default=False, nullable=False)
    token_version = Column(Integer, default=1, nullable=False)
    timezone = Column(String(64), default="Asia/Kolkata")
    language = Column(String(8), default="en")
    last_login_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    memberships = relationship("WorkspaceMember", back_populates="user", cascade="all, delete-orphan")


class Workspace(Base):
    __tablename__ = "workspaces"

    id = Column(String(36), primary_key=True, default=_uuid)
    name = Column(String(160), nullable=False)
    slug = Column(String(120), unique=True, nullable=False, index=True)
    industry = Column(String(100), default="Enterprise SaaS & Commerce")
    base_currency = Column(String(8), default="USD", nullable=False)
    fiscal_year_start_month = Column(Integer, default=1, nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False)
    active_dataset_id = Column(String(36), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    members = relationship("WorkspaceMember", back_populates="workspace", cascade="all, delete-orphan")
    datasets = relationship("Dataset", back_populates="workspace", cascade="all, delete-orphan")


class WorkspaceMember(Base):
    __tablename__ = "workspace_members"
    __table_args__ = (UniqueConstraint("workspace_id", "user_id", name="uq_workspace_user"),)

    id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role_name = Column(String(32), default="viewer", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    joined_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    workspace = relationship("Workspace", back_populates="members")
    user = relationship("User", back_populates="memberships")


class UserPreference(Base):
    __tablename__ = "user_preferences"
    __table_args__ = (UniqueConstraint("user_id", "workspace_id", name="uq_pref_user_ws"),)

    id = Column(String(36), primary_key=True, default=_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    theme = Column(String(16), default="dark", nullable=False)
    currency = Column(String(8), default="USD", nullable=False)
    reduced_motion = Column(Boolean, default=False, nullable=False)
    low_effects = Column(Boolean, default=False, nullable=False)
    sidebar_collapsed = Column(Boolean, default=False, nullable=False)
    email_notifications = Column(Boolean, default=True, nullable=False)
    ui_mode = Column(String(16), default="simple", nullable=False)  # simple, advanced
    language = Column(String(8), default="en", nullable=False)  # en, hi, mr
    date_format = Column(String(16), default="DD/MM/YYYY", nullable=False)
    financial_year_mode = Column(String(20), default="india_apr_mar", nullable=False)
    onboarding_completed = Column(Boolean, default=False, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class Dataset(Base):
    __tablename__ = "datasets"

    id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(180), nullable=False)
    description = Column(Text, default="")
    source_type = Column(String(40), default="csv", nullable=False)
    currency = Column(String(8), default="USD", nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False)
    row_count = Column(Integer, default=0, nullable=False)
    customer_count = Column(Integer, default=0, nullable=False)
    product_count = Column(Integer, default=0, nullable=False)
    date_min = Column(Date, nullable=True)
    date_max = Column(Date, nullable=True)
    has_cost_data = Column(Boolean, default=True, nullable=False)
    has_expense_data = Column(Boolean, default=True, nullable=False)
    has_date_data = Column(Boolean, default=True, nullable=False)
    has_customer_data = Column(Boolean, default=True, nullable=False)
    has_product_data = Column(Boolean, default=True, nullable=False)
    has_region_data = Column(Boolean, default=True, nullable=False)
    has_payment_data = Column(Boolean, default=True, nullable=False)
    has_profit_column = Column(Boolean, default=False, nullable=False)
    source_filename = Column(String(255), default="")
    source_file_path = Column(String(400), default="")
    capabilities_json = Column(JSON, default=dict)
    column_metadata = Column(JSON, default=dict)
    saved_mapping = Column(JSON, default=dict)
    warnings_json = Column(JSON, default=list)
    quality_score = Column(Float, default=100.0, nullable=False)
    quality_report = Column(JSON, default=dict)
    created_by = Column(String(36), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    workspace = relationship("Workspace", back_populates="datasets")


class ImportJob(Base):
    __tablename__ = "import_jobs"

    id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True, index=True)
    filename = Column(String(255), nullable=False)
    file_type = Column(String(16), nullable=False)
    file_size_bytes = Column(Integer, default=0, nullable=False)
    status = Column(String(32), default="pending", nullable=False)  # pending, processing, completed, failed
    progress = Column(Integer, default=0, nullable=False)
    total_rows = Column(Integer, default=0, nullable=False)
    imported_rows = Column(Integer, default=0, nullable=False)
    duplicate_rows = Column(Integer, default=0, nullable=False)
    invalid_rows = Column(Integer, default=0, nullable=False)
    column_mapping = Column(JSON, default=dict)
    transformations = Column(JSON, default=list)
    validation_errors = Column(JSON, default=list)
    warnings_json = Column(JSON, default=list)
    rejected_csv_path = Column(String(400), default="")
    sheet_name = Column(String(120), default="")
    header_row = Column(Integer, default=0, nullable=False)
    idempotency_key = Column(String(120), default="", index=True)
    created_by = Column(String(36), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (UniqueConstraint("dataset_id", "name", name="uq_category_dataset_name"),)

    id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(120), nullable=False)
    target_margin_pct = Column(Float, default=35.0, nullable=False)


class Customer(Base):
    __tablename__ = "customers"
    __table_args__ = (UniqueConstraint("dataset_id", "external_id", name="uq_customer_dataset_ext"),)

    id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    external_id = Column(String(80), nullable=False, index=True)
    name = Column(String(180), nullable=False)
    email = Column(String(255), default="")
    segment_tier = Column(String(40), default="Mid-Market")
    region = Column(String(80), default="North America", index=True)
    country = Column(String(80), default="United States")
    city = Column(String(80), default="")
    acquisition_channel = Column(String(60), default="Direct")
    first_order_date = Column(Date, nullable=True)


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (UniqueConstraint("dataset_id", "sku", name="uq_product_dataset_sku"),)

    id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    category_id = Column(String(36), ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True)
    sku = Column(String(80), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    category_name = Column(String(120), default="General", index=True)
    list_price = Column(Float, default=0.0, nullable=False)
    unit_cost = Column(Float, nullable=True)
    is_recurring = Column(Boolean, default=False, nullable=False)


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        Index("ix_orders_ws_ds_date", "workspace_id", "dataset_id", "order_date"),
        Index("ix_orders_ds_region", "dataset_id", "region"),
    )

    id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    external_order_id = Column(String(100), nullable=False, index=True)
    customer_id = Column(String(36), ForeignKey("customers.id", ondelete="SET NULL"), nullable=True, index=True)
    order_date = Column(Date, nullable=False, index=True)
    status = Column(String(32), default="completed", nullable=False)  # completed, refunded, partial_refund, cancelled, pending
    sales_channel = Column(String(60), default="Direct", index=True)
    region = Column(String(80), default="North America", index=True)
    country = Column(String(80), default="United States")
    is_recurring = Column(Boolean, default=False, nullable=False)
    gross_amount = Column(Float, default=0.0, nullable=False)
    discount_amount = Column(Float, default=0.0, nullable=False)
    tax_amount = Column(Float, default=0.0, nullable=False)
    shipping_cost = Column(Float, default=0.0, nullable=False)
    net_revenue = Column(Float, default=0.0, nullable=False)  # gross - discount - refund (excl tax)
    refund_amount = Column(Float, default=0.0, nullable=False)
    cogs_amount = Column(Float, nullable=True)
    profit_amount = Column(Float, nullable=True)
    custom_fields = Column(JSON, default=dict)
    payment_status = Column(String(32), default="paid", nullable=False)  # paid, partial, unpaid, mismatch
    payment_amount = Column(Float, default=0.0, nullable=False)
    is_duplicate_flag = Column(Boolean, default=False, nullable=False)
    notes = Column(String(255), default="")


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (Index("ix_order_items_ds_prod", "dataset_id", "product_id"),)

    id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    order_id = Column(String(36), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = Column(String(36), ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True)
    product_name = Column(String(200), default="Item", nullable=False)
    category_name = Column(String(120), default="General", index=True)
    quantity = Column(Integer, default=1, nullable=False)
    unit_price = Column(Float, default=0.0, nullable=False)
    list_price = Column(Float, default=0.0, nullable=False)
    discount_amount = Column(Float, default=0.0, nullable=False)
    line_revenue = Column(Float, default=0.0, nullable=False)  # qty * unit_price - discount
    unit_cost = Column(Float, nullable=True)
    line_cogs = Column(Float, nullable=True)


class Payment(Base):
    __tablename__ = "payments"

    id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    order_id = Column(String(36), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    payment_date = Column(Date, nullable=False, index=True)
    method = Column(String(40), default="credit_card", nullable=False)
    expected_amount = Column(Float, default=0.0, nullable=False)
    amount_paid = Column(Float, default=0.0, nullable=False)
    status = Column(String(32), default="settled", nullable=False)  # settled, missing, discrepancy


class Refund(Base):
    __tablename__ = "refunds"

    id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    order_id = Column(String(36), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    refund_date = Column(Date, nullable=False, index=True)
    amount = Column(Float, default=0.0, nullable=False)
    reason = Column(String(120), default="Customer Request")


class Expense(Base):
    __tablename__ = "expenses"
    __table_args__ = (Index("ix_expenses_ds_date", "dataset_id", "expense_date"),)

    id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    expense_date = Column(Date, nullable=False, index=True)
    category = Column(String(80), nullable=False, index=True)  # Marketing, Payroll, Cloud Infra, Operations, G&A, R&D
    department = Column(String(80), default="Operations")
    vendor = Column(String(120), default="")
    amount = Column(Float, default=0.0, nullable=False)
    budget_amount = Column(Float, nullable=True)
    description = Column(String(255), default="")
    is_fixed = Column(Boolean, default=False, nullable=False)


class ForecastRun(Base):
    __tablename__ = "forecast_runs"

    id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    target = Column(String(32), default="revenue", nullable=False)  # revenue, orders
    horizon_days = Column(Integer, default=90, nullable=False)
    selected_model = Column(String(64), nullable=False)
    metrics_json = Column(JSON, default=dict)
    model_comparison = Column(JSON, default=list)
    assumptions = Column(JSON, default=list)
    data_points = Column(Integer, default=0, nullable=False)
    model_artifact_path = Column(String(255), default="")
    status = Column(String(32), default="completed", nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ForecastResult(Base):
    __tablename__ = "forecast_results"
    __table_args__ = (Index("ix_forecast_results_run", "forecast_run_id", "target_date"),)

    id = Column(String(36), primary_key=True, default=_uuid)
    forecast_run_id = Column(String(36), ForeignKey("forecast_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    target_date = Column(Date, nullable=False)
    predicted_value = Column(Float, nullable=False)
    lower_bound = Column(Float, nullable=False)
    upper_bound = Column(Float, nullable=False)
    is_actual = Column(Boolean, default=False, nullable=False)


class Anomaly(Base):
    __tablename__ = "anomalies"
    __table_args__ = (Index("ix_anomalies_ds_status", "dataset_id", "status"),)

    id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    detection_date = Column(Date, nullable=False, index=True)
    domain = Column(String(40), nullable=False)  # revenue, expenses, transactions, refunds, discounts, margins, volume
    method = Column(String(60), nullable=False)  # Isolation Forest, Z-Score, IQR, Residual
    severity = Column(String(20), nullable=False)  # low, medium, high, critical
    metric_value = Column(Float, default=0.0, nullable=False)
    expected_value = Column(Float, default=0.0, nullable=False)
    deviation_pct = Column(Float, default=0.0, nullable=False)
    affected_reference = Column(String(120), default="")
    title = Column(String(200), nullable=False)
    explanation = Column(Text, default="")
    status = Column(String(24), default="open", nullable=False)  # open, reviewed, resolved
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)


class LeakageFinding(Base):
    __tablename__ = "leakage_findings"
    __table_args__ = (Index("ix_leakage_ds_status", "dataset_id", "status"),)

    id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    order_id = Column(String(36), ForeignKey("orders.id", ondelete="SET NULL"), nullable=True, index=True)
    external_order_id = Column(String(100), default="")
    category = Column(String(60), nullable=False, index=True)
    severity = Column(String(20), nullable=False)
    confidence_type = Column(String(24), default="suspected", nullable=False)  # confirmed, suspected
    estimated_amount = Column(Float, default=0.0, nullable=False)
    detection_date = Column(Date, nullable=True)
    evidence = Column(Text, default="")
    recommended_action = Column(Text, default="")
    status = Column(String(24), default="open", nullable=False)  # open, investigating, resolved
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)


class Recommendation(Base):
    __tablename__ = "recommendations"

    id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    rec_key = Column(String(120), nullable=False, index=True)
    title = Column(String(220), nullable=False)
    category = Column(String(60), nullable=False)
    priority = Column(String(20), nullable=False)  # critical, high, medium, low
    confidence = Column(String(24), default="High", nullable=False)
    estimated_impact = Column(Float, default=0.0, nullable=False)
    supporting_data = Column(JSON, default=dict)
    explanation = Column(Text, default="")
    suggested_action = Column(Text, default="")
    status = Column(String(24), default="active", nullable=False)  # active, accepted, dismissed
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)


class SavedScenario(Base):
    __tablename__ = "saved_scenarios"

    id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(140), nullable=False)
    scenario_type = Column(String(32), default="custom", nullable=False)  # baseline, optimistic, realistic, pessimistic, custom
    description = Column(Text, default="")
    parameters = Column(JSON, default=dict, nullable=False)
    results = Column(JSON, default=dict, nullable=False)
    created_by = Column(String(36), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ReportRecord(Base):
    __tablename__ = "reports"

    id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True, index=True)
    name = Column(String(200), nullable=False)
    report_type = Column(String(60), nullable=False)
    file_format = Column(String(16), nullable=False)  # pdf, xlsx, csv
    file_path = Column(String(400), nullable=False)
    file_size_bytes = Column(Integer, default=0, nullable=False)
    filters_applied = Column(JSON, default=dict)
    created_by = Column(String(36), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    title = Column(String(180), nullable=False)
    message = Column(Text, nullable=False)
    severity = Column(String(20), default="info", nullable=False)  # info, success, warning, critical
    category = Column(String(40), default="system", nullable=False)
    link = Column(String(160), default="")
    is_read = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(36), nullable=True, index=True)
    user_email = Column(String(255), default="system")
    action = Column(String(80), nullable=False, index=True)
    resource_type = Column(String(60), default="")
    resource_id = Column(String(80), default="")
    details = Column(JSON, default=dict)
    ip_address = Column(String(64), default="")
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)


class DataSourceConfig(Base):
    __tablename__ = "data_sources"

    id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(140), nullable=False)
    connector_type = Column(String(40), nullable=False)  # csv_upload, demo_seed, postgresql, supabase, rest_webhook
    status = Column(String(24), default="active", nullable=False)  # active, ready, configured, disconnected
    last_sync_at = Column(DateTime(timezone=True), nullable=True)
    config_meta = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)


class AuthToken(Base):
    __tablename__ = "auth_tokens"

    id = Column(String(36), primary_key=True, default=_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    purpose = Column(String(32), nullable=False, index=True)  # password_reset, email_verification
    token_hash = Column(String(64), unique=True, nullable=False, index=True)  # SHA-256 hex only
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)


class EmailOutbox(Base):
    __tablename__ = "email_outbox"

    id = Column(String(36), primary_key=True, default=_uuid)
    to_email = Column(String(255), nullable=False, index=True)
    subject = Column(String(255), nullable=False)
    template_type = Column(String(40), nullable=False)  # welcome, verify_email, password_reset, password_changed, security
    delivery_status = Column(String(32), default="logged_dev_only", nullable=False)  # sent, failed, logged_dev_only
    provider = Column(String(32), default="unconfigured", nullable=False)
    error_detail = Column(Text, default="")
    action_url = Column(String(500), default="")
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)


class CleaningRun(Base):
    __tablename__ = "cleaning_runs"

    id = Column(String(36), primary_key=True, default=_uuid)
    workspace_id = Column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=True, index=True)
    filename = Column(String(255), default="")
    status = Column(String(24), default="completed", nullable=False)  # completed, undone, failed
    original_rows = Column(Integer, default=0, nullable=False)
    cleaned_rows = Column(Integer, default=0, nullable=False)
    missing_found = Column(Integer, default=0, nullable=False)
    duplicates_flagged = Column(Integer, default=0, nullable=False)
    outliers_flagged = Column(Integer, default=0, nullable=False)
    formatting_fixed = Column(Integer, default=0, nullable=False)
    quality_score_before = Column(Float, default=0.0, nullable=False)
    quality_score_after = Column(Float, default=0.0, nullable=False)
    transformations = Column(JSON, default=list)
    column_summary = Column(JSON, default=list)
    cleaned_csv_path = Column(String(400), default="")
    report_json_path = Column(String(400), default="")
    created_by = Column(String(36), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

