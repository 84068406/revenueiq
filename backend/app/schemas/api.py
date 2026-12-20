from __future__ import annotations

from datetime import date, datetime
from typing import Any, List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Auth ---
class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=4, max_length=128)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=160)
    workspace_name: str = Field(default="My Enterprise Workspace", min_length=2, max_length=160)
    industry: str = Field(default="Technology & SaaS", max_length=100)


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=4, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class UserSummary(ORMModel):
    id: str
    email: str
    full_name: str
    job_title: str
    avatar_initials: str
    is_demo: bool
    role: str = "viewer"
    workspace_id: str = ""
    workspace_name: str = ""
    currency: str = "USD"


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserSummary


# --- Workspaces & Users ---
class WorkspaceUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    industry: Optional[str] = Field(default=None, max_length=100)
    base_currency: Optional[str] = Field(default=None, max_length=8)
    active_dataset_id: Optional[str] = None


class UserInviteRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=8, max_length=128)
    role_name: str = Field(pattern="^(admin|manager|analyst|viewer)$")
    job_title: str = Field(default="Analyst", max_length=120)


class MemberRoleUpdate(BaseModel):
    role_name: Optional[str] = Field(default=None, pattern="^(admin|manager|analyst|viewer)$")
    is_active: Optional[bool] = None


class PreferencesUpdate(BaseModel):
    theme: Optional[str] = Field(default=None, pattern="^(dark|light|system)$")
    currency: Optional[str] = Field(default=None, max_length=8)
    reduced_motion: Optional[bool] = None
    low_effects: Optional[bool] = None
    sidebar_collapsed: Optional[bool] = None
    email_notifications: Optional[bool] = None
    ui_mode: Optional[str] = Field(default=None, pattern="^(simple|advanced)$")
    language: Optional[str] = Field(default=None, pattern="^(en|hi|mr)$")
    date_format: Optional[str] = Field(default=None, pattern="^(DD/MM/YYYY|MM/DD/YYYY|YYYY-MM-DD)$")
    financial_year_mode: Optional[str] = Field(default=None, pattern="^(india_apr_mar|calendar)$")
    onboarding_completed: Optional[bool] = None


# --- Datasets ---
class DatasetOut(ORMModel):
    id: str
    name: str
    description: str
    source_type: str
    currency: str
    is_demo: bool
    row_count: int
    customer_count: int
    product_count: int
    date_min: Optional[date] = None
    date_max: Optional[date] = None
    has_cost_data: bool
    has_expense_data: bool
    quality_score: float
    created_at: datetime


class ExpenseCreate(BaseModel):
    expense_date: date
    category: str = Field(min_length=2, max_length=80)
    department: str = Field(default="Operations", max_length=80)
    vendor: str = Field(default="", max_length=120)
    amount: float = Field(gt=0)
    budget_amount: Optional[float] = Field(default=None, ge=0)
    description: str = Field(default="", max_length=255)
    is_fixed: bool = False


# --- Status updates ---
class StatusUpdateRequest(BaseModel):
    status: str = Field(min_length=2, max_length=32)


# --- Forecasting ---
class ForecastRequest(BaseModel):
    dataset_id: Optional[str] = None
    target: str = Field(default="revenue", pattern="^(revenue|orders)$")
    horizon_days: int = Field(default=90, ge=7, le=365)


# --- Simulator & Scenarios ---
class SimulationParams(BaseModel):
    price_change_pct: float = Field(default=0.0, ge=-50.0, le=100.0)
    volume_change_pct: float = Field(default=0.0, ge=-80.0, le=200.0)
    discount_change_pct: float = Field(default=0.0, ge=-100.0, le=100.0)
    opex_change_pct: float = Field(default=0.0, ge=-60.0, le=150.0)
    marketing_change_pct: float = Field(default=0.0, ge=-80.0, le=200.0)
    shipping_change_pct: float = Field(default=0.0, ge=-60.0, le=150.0)
    cogs_change_pct: float = Field(default=0.0, ge=-50.0, le=100.0)
    acquisition_change_pct: float = Field(default=0.0, ge=-50.0, le=200.0)
    retention_change_pts: float = Field(default=0.0, ge=-30.0, le=30.0)
    growth_rate_pct: float = Field(default=0.0, ge=-50.0, le=150.0)
    enable_elasticity: bool = False
    price_elasticity: float = Field(default=-0.8, ge=-3.0, le=0.0)


class ScenarioCreate(BaseModel):
    name: str = Field(min_length=2, max_length=140)
    scenario_type: str = Field(default="custom", pattern="^(baseline|optimistic|realistic|pessimistic|custom)$")
    description: str = Field(default="", max_length=500)
    parameters: SimulationParams


# --- Reports ---
class ReportGenerateRequest(BaseModel):
    dataset_id: Optional[str] = None
    report_type: str = Field(
        pattern="^(executive_summary|monthly_revenue|profitability|customer_intelligence|forecast|revenue_leakage|scenario_comparison)$"
    )
    file_format: str = Field(pattern="^(pdf|xlsx|csv)$")
    name: Optional[str] = Field(default=None, max_length=200)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    region: Optional[str] = None
    category: Optional[str] = None


# --- Data sources ---
class DataSourceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=140)
    connector_type: str = Field(pattern="^(csv_upload|postgresql|supabase|rest_webhook)$")
    config_meta: dict[str, Any] = Field(default_factory=dict)


class MessageResponse(BaseModel):
    message: str
    data: Optional[dict[str, Any]] = None
    items: Optional[List[Any]] = None
