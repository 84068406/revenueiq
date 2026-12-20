from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, List

from sqlalchemy.orm import Session

from app.core.config import BASE_DIR, get_settings
from app.core.security import hash_password
from app.models.entities import (
    Category,
    Customer,
    DataSourceConfig,
    Dataset,
    Expense,
    Order,
    OrderItem,
    Payment,
    Product,
    Refund,
    Role,
    SavedScenario,
    User,
    UserPreference,
    Workspace,
    WorkspaceMember,
)
from app.services.audit_service import log_audit, push_notification

settings = get_settings()

ROLE_DEFINITIONS = [
    ("admin", "Full workspace administration, RBAC, imports, reports, and settings", ["*"]),
    ("manager", "Business oversight, analytics, forecasting, scenarios, reports, and reviews", ["read", "analyze", "export", "review", "simulate", "import"]),
    ("analyst", "Data analysis, imports, forecasting, anomaly investigation, and reports", ["read", "analyze", "export", "review", "import"]),
    ("viewer", "Read-only executive dashboard and report viewing", ["read"]),
]

CATEGORIES = [
    ("Cloud Platform", 62.0),
    ("Analytics Suite", 68.0),
    ("Security Modules", 58.0),
    ("Professional Services", 38.0),
    ("Enterprise Hardware", 24.0),
    ("Training & Support", 52.0),
]

PRODUCTS = [
    ("SKU-CLD-001", "RevenueIQ Cloud Core", "Cloud Platform", 4800.0, 1450.0, True),
    ("SKU-CLD-002", "Enterprise Data Lake Node", "Cloud Platform", 7200.0, 2600.0, True),
    ("SKU-CLD-003", "Real-Time Stream Connector", "Cloud Platform", 1850.0, 620.0, True),
    ("SKU-ANL-001", "BI Command Workspace", "Analytics Suite", 3200.0, 780.0, True),
    ("SKU-ANL-002", "Predictive ML Add-On", "Analytics Suite", 4100.0, 1150.0, True),
    ("SKU-ANL-003", "Executive Board Pack", "Analytics Suite", 1600.0, 390.0, True),
    ("SKU-SEC-001", "Zero-Trust Identity Shield", "Security Modules", 2900.0, 960.0, True),
    ("SKU-SEC-002", "SOC2 Compliance Vault", "Security Modules", 3600.0, 1280.0, True),
    ("SKU-SEC-003", "Audit Telemetry Engine", "Security Modules", 2100.0, 740.0, True),
    ("SKU-SRV-001", "Enterprise Onboarding", "Professional Services", 6500.0, 3900.0, False),
    ("SKU-SRV-002", "Data Migration Advisory", "Professional Services", 8400.0, 5200.0, False),
    ("SKU-SRV-003", "Custom Integration Sprint", "Professional Services", 5400.0, 3450.0, False),
    ("SKU-HW-001", "Edge Telemetry Gateway", "Enterprise Hardware", 2400.0, 1980.0, False),
    ("SKU-HW-002", "Legacy Rack Appliance", "Enterprise Hardware", 3100.0, 3050.0, False),  # intentionally thin/negative margin risk
    ("SKU-HW-003", "On-Prem Sensor Kit", "Enterprise Hardware", 1450.0, 1160.0, False),
    ("SKU-TRN-001", "Executive Analytics Academy", "Training & Support", 2200.0, 820.0, False),
    ("SKU-TRN-002", "Dedicated TAM Support", "Training & Support", 3900.0, 1520.0, True),
    ("SKU-TRN-003", "Priority SLA Pack", "Training & Support", 1200.0, 490.0, True),
]

REGIONS = [
    ("North America", 0.38, [("United States", "New York"), ("United States", "San Francisco"), ("United States", "Austin"), ("Canada", "Toronto")]),
    ("Europe", 0.27, [("United Kingdom", "London"), ("Germany", "Berlin"), ("France", "Paris"), ("Netherlands", "Amsterdam")]),
    ("Asia-Pacific", 0.20, [("India", "Bengaluru"), ("India", "Mumbai"), ("Singapore", "Singapore"), ("Australia", "Sydney"), ("Japan", "Tokyo")]),
    ("Latin America", 0.09, [("Brazil", "Sao Paulo"), ("Mexico", "Mexico City"), ("Colombia", "Bogota")]),
    ("Middle East & Africa", 0.06, [("UAE", "Dubai"), ("South Africa", "Cape Town"), ("Saudi Arabia", "Riyadh")]),
]

CHANNELS = ["Direct", "Partner", "Self-Serve", "Enterprise Sales", "Marketplace"]
CHANNEL_WEIGHTS = [0.30, 0.20, 0.18, 0.22, 0.10]
COMPANY_PREFIXES = [
    "Apex", "Nova", "Vertex", "Horizon", "Meridian", "Stratos", "Quantum", "Zenith",
    "Cobalt", "Vanguard", "Catalyst", "Helios", "Nexus", "Aether", "Solstice", "Orion",
    "Pinnacle", "Kestrel", "Luminary", "Vector", "Atlas", "Aurora", "Prism", "Kinetic",
]
COMPANY_SUFFIXES = [
    "Systems", "Technologies", "Holdings", "Capital", "Logistics", "Health", "Energy",
    "Retail Group", "Financial", "Networks", "BioLabs", "Manufacturing", "Digital", "Cloud",
]
EXPENSE_CATS = [
    ("Payroll", "People & Engineering", "Global Payroll Services", 58000, 74000, True),
    ("Marketing", "Growth", "Omnichannel Media Group", 16000, 29000, False),
    ("Cloud Infra", "Engineering", "CloudScale Hosting", 11000, 18500, False),
    ("R&D", "Product", "AI Research Labs", 14000, 22000, True),
    ("Operations", "Operations", "Enterprise Ops Partners", 8500, 14500, False),
    ("G&A", "Finance & Legal", "LexCorp Advisory", 7200, 12000, True),
]


def ensure_roles(db: Session) -> None:
    existing = {r.name for r in db.query(Role).all()}
    for name, desc, perms in ROLE_DEFINITIONS:
        if name not in existing:
            db.add(Role(name=name, description=desc, permissions=perms))
    db.commit()


def seed_demo_environment(db: Session) -> None:
    ensure_roles(db)
    existing_ws = db.query(Workspace).filter(Workspace.slug == "demo-enterprise").first()
    if existing_ws:
        return

    rng = random.Random(202612)

    ws = Workspace(
        name="RevenueIQ Global Enterprise",
        slug="demo-enterprise",
        industry="Enterprise SaaS & Cloud Intelligence",
        base_currency="USD",
        fiscal_year_start_month=1,
        is_demo=True,
    )
    db.add(ws)
    db.flush()

    users_spec = [
        (settings.DEMO_ADMIN_EMAIL, "Shubham Pathak", settings.DEMO_ADMIN_PASSWORD, "Chief Revenue Architect", "SP", "admin"),
        ("manager@revenueiq.app", "Elena Rostova", "RevenueIQ#Manager2026", "VP of Finance", "ER", "manager"),
        ("analyst@revenueiq.app", "Marcus Chen", "RevenueIQ#Analyst2026", "Lead Data Analyst", "MC", "analyst"),
        ("viewer@revenueiq.app", "Priya Nair", "RevenueIQ#Viewer2026", "Executive Board Viewer", "PN", "viewer"),
    ]
    admin_user = None
    for email, name, pwd, title, initials, role in users_spec:
        user = db.query(User).filter(User.email == email).first()
        if not user:
            user = User(
                email=email,
                full_name=name,
                hashed_password=hash_password(pwd),
                job_title=title,
                avatar_initials=initials,
                is_active=True,
                is_demo=True,
            )
            db.add(user)
            db.flush()
        if role == "admin":
            admin_user = user
        db.add(WorkspaceMember(workspace_id=ws.id, user_id=user.id, role_name=role, is_active=True))
        db.add(
            UserPreference(
                user_id=user.id,
                workspace_id=ws.id,
                theme="dark",
                currency="USD",
                reduced_motion=False,
                low_effects=False,
            )
        )

    dataset = Dataset(
        workspace_id=ws.id,
        name="Global Enterprise FY25–FY26 (Demo Dataset)",
        description="Clearly labelled demonstration dataset spanning 18 months of enterprise SaaS, services, and hardware transactions with injected anomalies and leakage patterns for live evaluation.",
        source_type="demo_seed",
        currency="USD",
        is_demo=True,
        has_cost_data=True,
        has_expense_data=True,
        quality_score=96.4,
        created_by=admin_user.id if admin_user else None,
    )
    db.add(dataset)
    db.flush()
    ws.active_dataset_id = dataset.id

    # Categories
    cat_map: Dict[str, Category] = {}
    for cat_name, target_margin in CATEGORIES:
        c = Category(workspace_id=ws.id, dataset_id=dataset.id, name=cat_name, target_margin_pct=target_margin)
        db.add(c)
        cat_map[cat_name] = c
    db.flush()

    # Products
    prod_list: List[Product] = []
    for sku, name, cat_name, list_price, unit_cost, is_rec in PRODUCTS:
        p = Product(
            workspace_id=ws.id,
            dataset_id=dataset.id,
            category_id=cat_map[cat_name].id,
            sku=sku,
            name=name,
            category_name=cat_name,
            list_price=list_price,
            unit_cost=unit_cost,
            is_recurring=is_rec,
        )
        db.add(p)
        prod_list.append(p)
    db.flush()

    # Customers
    today = date.today()
    start_date = today - timedelta(days=545)  # ~18 months
    customers: List[Customer] = []
    region_names = [r[0] for r in REGIONS]
    region_weights = [r[1] for r in REGIONS]
    region_locs = {r[0]: r[2] for r in REGIONS}

    for i in range(1, 241):
        reg = rng.choices(region_names, weights=region_weights, k=1)[0]
        country, city = rng.choice(region_locs[reg])
        prefix = rng.choice(COMPANY_PREFIXES)
        suffix = rng.choice(COMPANY_SUFFIXES)
        tier = rng.choices(["Enterprise", "Mid-Market", "SMB"], weights=[0.24, 0.46, 0.30], k=1)[0]
        # Stagger customer acquisition across history
        acq_offset = int(rng.betavariate(1.6, 2.2) * 510)
        first_dt = start_date + timedelta(days=acq_offset)
        cust = Customer(
            workspace_id=ws.id,
            dataset_id=dataset.id,
            external_id=f"CUST-{i:04d}",
            name=f"{prefix} {suffix} {i}" if i % 7 == 0 else f"{prefix} {suffix}",
            email=f"billing@{prefix.lower()}{i}.example.com",
            segment_tier=tier,
            region=reg,
            country=country,
            city=city,
            acquisition_channel=rng.choices(CHANNELS, weights=CHANNEL_WEIGHTS, k=1)[0],
            first_order_date=first_dt,
        )
        db.add(cust)
        customers.append(cust)
    db.flush()

    # Make ~40 customers high-frequency "champions", ~35 churned/inactive
    champion_ids = customers[:40]
    inactive_ids = customers[205:]
    regular_ids = customers[40:205]

    orders_rows: List[Order] = []
    sample_csv_rows: List[dict] = []

    order_seq = 1
    current_day = start_date
    total_days = (today - start_date).days
    while current_day <= today:
        day_index = (current_day - start_date).days
        # Upward enterprise growth trend + weekly seasonality + Q4 lift
        trend_factor = 1.0 + 0.55 * (day_index / max(total_days, 1))
        dow_factor = 0.55 if current_day.weekday() >= 5 else 1.12
        month_season = {1: 0.90, 2: 0.95, 3: 1.08, 4: 0.98, 5: 1.02, 6: 1.10, 7: 0.96, 8: 0.94, 9: 1.06, 10: 1.12, 11: 1.24, 12: 1.20}[current_day.month]
        daily_orders = max(1, int(round(rng.gauss(3.8 * trend_factor * dow_factor * month_season, 1.3))))

        # Deliberate anomaly spike & dip days for ML anomaly detection
        is_spike_day = day_index in (total_days - 28, total_days - 105)
        is_dip_day = day_index in (total_days - 52,)
        if is_spike_day:
            daily_orders = max(daily_orders, 11)
        elif is_dip_day:
            daily_orders = 1

        for _ in range(daily_orders):
            r_pick = rng.random()
            if r_pick < 0.34:
                cust = rng.choice(champion_ids)
            elif r_pick < 0.88 or day_index > total_days - 160:
                cust = rng.choice(regular_ids)
            else:
                cust = rng.choice(inactive_ids)

            if cust.first_order_date and current_day < cust.first_order_date:
                order_dt = cust.first_order_date
            else:
                order_dt = current_day

            channel = rng.choices(CHANNELS, weights=CHANNEL_WEIGHTS, k=1)[0]
            items_count = 1 if rng.random() < 0.68 else (2 if rng.random() < 0.78 else 3)
            chosen_prods = rng.sample(prod_list, k=items_count)

            gross = 0.0
            total_disc = 0.0
            total_cogs = 0.0
            has_recurring = False
            order_items_buf: List[OrderItem] = []

            # Occasionally inject excessive discount or negative margin leakage
            excessive_disc_flag = rng.random() < 0.022
            for p in chosen_prods:
                tier_qty_mult = 2 if cust.segment_tier == "Enterprise" and rng.random() < 0.45 else 1
                qty = max(1, int(rng.choice([1, 1, 2, 3]) * tier_qty_mult))
                if is_spike_day:
                    qty = max(qty, 3)
                unit_price = p.list_price
                line_gross = unit_price * qty

                disc_pct = rng.uniform(0.02, 0.14) if rng.random() < 0.55 else 0.0
                if excessive_disc_flag:
                    disc_pct = rng.uniform(0.36, 0.52)
                disc_amt = round(line_gross * disc_pct, 2)
                line_rev = round(line_gross - disc_amt, 2)
                line_cogs = round((p.unit_cost or 0.0) * qty, 2)

                gross += line_gross
                total_disc += disc_amt
                total_cogs += line_cogs
                if p.is_recurring:
                    has_recurring = True

                order_items_buf.append(
                    OrderItem(
                        workspace_id=ws.id,
                        dataset_id=dataset.id,
                        product_id=p.id,
                        product_name=p.name,
                        category_name=p.category_name,
                        quantity=qty,
                        unit_price=unit_price,
                        list_price=p.list_price,
                        discount_amount=disc_amt,
                        line_revenue=line_rev,
                        unit_cost=p.unit_cost,
                        line_cogs=line_cogs,
                    )
                )

            tax_amt = round((gross - total_disc) * rng.choice([0.0, 0.07, 0.08, 0.10, 0.18]), 2)
            # Shipping cost: occasionally unusually high
            shipping_cost = round(rng.uniform(18, 95), 2)
            if rng.random() < 0.015:
                shipping_cost = round(rng.uniform(480, 960), 2)

            # Refunds: slightly higher on hardware
            refund_amt = 0.0
            status = "completed"
            refund_prob = 0.075 if any(it.category_name == "Enterprise Hardware" for it in order_items_buf) else 0.032
            if rng.random() < refund_prob:
                if rng.random() < 0.45:
                    refund_amt = round(gross - total_disc, 2)
                    status = "refunded"
                else:
                    refund_amt = round((gross - total_disc) * rng.uniform(0.25, 0.65), 2)
                    status = "partial_refund"

            net_rev = round(max(0.0, gross - total_disc - refund_amt), 2)
            expected_pay = round(gross - total_disc + tax_amt, 2)
            pay_status = "paid"
            pay_amt = expected_pay

            # Inject rare payment discrepancies / missing payments
            pay_roll = rng.random()
            if status == "completed" and pay_roll < 0.014:
                pay_status = "mismatch"
                pay_amt = round(expected_pay * rng.uniform(0.65, 0.88), 2)
            elif status == "completed" and pay_roll < 0.021:
                pay_status = "unpaid"
                pay_amt = 0.0

            ext_id = f"INV-{order_dt.year}-{order_seq:05d}"
            order_seq += 1

            ord_obj = Order(
                workspace_id=ws.id,
                dataset_id=dataset.id,
                external_order_id=ext_id,
                customer_id=cust.id,
                order_date=order_dt,
                status=status,
                sales_channel=channel,
                region=cust.region,
                country=cust.country,
                is_recurring=has_recurring,
                gross_amount=round(gross, 2),
                discount_amount=round(total_disc, 2),
                tax_amount=tax_amt,
                shipping_cost=shipping_cost,
                net_revenue=net_rev,
                refund_amount=refund_amt,
                cogs_amount=round(total_cogs, 2),
                payment_status=pay_status,
                payment_amount=pay_amt,
                is_duplicate_flag=False,
            )
            db.add(ord_obj)
            db.flush()

            for item in order_items_buf:
                item.order_id = ord_obj.id
                db.add(item)

            pay_rec_status = "settled" if pay_status == "paid" else ("missing" if pay_status == "unpaid" else "discrepancy")
            db.add(
                Payment(
                    workspace_id=ws.id,
                    dataset_id=dataset.id,
                    order_id=ord_obj.id,
                    payment_date=order_dt + timedelta(days=rng.randint(0, 3)),
                    method=rng.choice(["wire_transfer", "credit_card", "ach", "invoice_net30"]),
                    expected_amount=expected_pay,
                    amount_paid=pay_amt,
                    status=pay_rec_status,
                )
            )

            if refund_amt > 0:
                db.add(
                    Refund(
                        workspace_id=ws.id,
                        dataset_id=dataset.id,
                        order_id=ord_obj.id,
                        refund_date=min(today, order_dt + timedelta(days=rng.randint(3, 21))),
                        amount=refund_amt,
                        reason=rng.choice(["Service SLA", "Hardware Defect", "Contract Adjustment", "Duplicate Charge", "Budget Freeze"]),
                    )
                )

            orders_rows.append(ord_obj)

            if len(sample_csv_rows) < 300:
                first_it = order_items_buf[0]
                sample_csv_rows.append({
                    "order_id": ext_id,
                    "order_date": order_dt.isoformat(),
                    "customer_id": cust.external_id,
                    "customer_name": cust.name,
                    "region": cust.region,
                    "country": cust.country,
                    "sales_channel": channel,
                    "product_sku": chosen_prods[0].sku,
                    "product_name": first_it.product_name,
                    "category": first_it.category_name,
                    "quantity": first_it.quantity,
                    "unit_price": first_it.unit_price,
                    "discount_amount": round(total_disc, 2),
                    "tax_amount": tax_amt,
                    "shipping_cost": shipping_cost,
                    "refund_amount": refund_amt,
                    "unit_cost": first_it.unit_cost or 0.0,
                    "payment_amount": pay_amt,
                    "is_recurring": str(has_recurring).lower(),
                })

        current_day += timedelta(days=1)

    # Inject 4 realistic duplicate transactions for Revenue Leakage detection
    if len(orders_rows) > 50:
        for dup_src in rng.sample(orders_rows[-180:], k=4):
            dup_ord = Order(
                workspace_id=ws.id,
                dataset_id=dataset.id,
                external_order_id=f"{dup_src.external_order_id}-DUP",
                customer_id=dup_src.customer_id,
                order_date=dup_src.order_date,
                status="completed",
                sales_channel=dup_src.sales_channel,
                region=dup_src.region,
                country=dup_src.country,
                is_recurring=dup_src.is_recurring,
                gross_amount=dup_src.gross_amount,
                discount_amount=dup_src.discount_amount,
                tax_amount=dup_src.tax_amount,
                shipping_cost=dup_src.shipping_cost,
                net_revenue=dup_src.net_revenue,
                refund_amount=0.0,
                cogs_amount=dup_src.cogs_amount,
                payment_status="paid",
                payment_amount=dup_src.payment_amount,
                is_duplicate_flag=True,
                notes="Suspected duplicate billing record",
            )
            db.add(dup_ord)
            orders_rows.append(dup_ord)

    # Expenses across each month of the 18-month range
    m_cursor = date(start_date.year, start_date.month, 1)
    while m_cursor <= today:
        month_growth = 1.0 + 0.25 * (((m_cursor - start_date).days) / max(total_days, 1))
        for cat, dept, vendor, lo, hi, is_fixed in EXPENSE_CATS:
            base = rng.uniform(lo, hi) * month_growth
            # Inject one unusual marketing spike for anomaly detection
            if cat == "Marketing" and m_cursor.year == today.year and m_cursor.month == max(1, today.month - 2):
                base *= 2.15
            budget = round(rng.uniform(lo, hi) * month_growth * 0.96, 2)
            db.add(
                Expense(
                    workspace_id=ws.id,
                    dataset_id=dataset.id,
                    expense_date=min(today, date(m_cursor.year, m_cursor.month, min(25, 5 + rng.randint(0, 18)))),
                    category=cat,
                    department=dept,
                    vendor=vendor,
                    amount=round(base, 2),
                    budget_amount=budget,
                    description=f"Monthly {cat} operating expense ({m_cursor.strftime('%b %Y')})",
                    is_fixed=is_fixed,
                )
            )
        if m_cursor.month == 12:
            m_cursor = date(m_cursor.year + 1, 1, 1)
        else:
            m_cursor = date(m_cursor.year, m_cursor.month + 1, 1)

    dataset.row_count = len(orders_rows)
    dataset.customer_count = len(customers)
    dataset.product_count = len(prod_list)
    dataset.date_min = start_date
    dataset.date_max = today
    dataset.quality_report = {
        "overall_score": 96.4,
        "completeness": 99.1,
        "uniqueness": 99.8,
        "validity": 95.6,
        "consistency": 91.2,
        "missing_values": 0,
        "duplicate_records": 4,
        "invalid_records": 0,
        "currency_normalized": True,
        "has_cost_data": True,
        "has_expense_data": True,
        "transformations": [
            "Normalized all currency fields to USD",
            "Validated ISO-8601 order dates across 18 months",
            "Computed net_revenue = gross_amount - discount_amount - refund_amount (excluding tax)",
            "Flagged 4 potential duplicate billing records without silent deletion",
        ],
    }

    # Default data sources
    db.add_all([
        DataSourceConfig(workspace_id=ws.id, name="RevenueIQ Demo Enterprise Seed", connector_type="demo_seed", status="active", config_meta={"dataset": dataset.name}),
        DataSourceConfig(workspace_id=ws.id, name="CSV / XLSX / JSON Uploader", connector_type="csv_upload", status="ready", config_meta={"max_mb": settings.MAX_UPLOAD_MB}),
        DataSourceConfig(workspace_id=ws.id, name="PostgreSQL / Supabase Connector", connector_type="supabase", status="configured", config_meta={"mode": "env_configured"}),
        DataSourceConfig(workspace_id=ws.id, name="REST Webhook Ingestion", connector_type="rest_webhook", status="ready", config_meta={"endpoint": "/api/v1/imports/upload"}),
    ])

    # Default saved scenarios
    db.flush()
    from app.services.simulator_service import compute_simulation
    from app.schemas.api import SimulationParams

    presets = [
        ("FY27 Baseline", "baseline", "Current trajectory with no operational changes.", SimulationParams()),
        ("Optimistic Expansion", "optimistic", "Strong pricing power (+6%), volume lift (+14%), and disciplined discounting (-20%).", SimulationParams(price_change_pct=6, volume_change_pct=14, discount_change_pct=-20, retention_change_pts=4, growth_rate_pct=8)),
        ("Realistic Target", "realistic", "Balanced execution with moderate growth (+7%) and cost efficiency (-4% OpEx).", SimulationParams(price_change_pct=3, volume_change_pct=7, discount_change_pct=-10, opex_change_pct=-4, growth_rate_pct=3)),
        ("Pessimistic Downside", "pessimistic", "Macro headwinds causing lower volume (-12%), higher discounts (+20%), and rising costs (+8%).", SimulationParams(volume_change_pct=-12, discount_change_pct=20, opex_change_pct=8, cogs_change_pct=5, retention_change_pts=-5)),
    ]
    for sc_name, sc_type, sc_desc, sc_params in presets:
        res = compute_simulation(db, ws.id, dataset.id, sc_params)
        db.add(
            SavedScenario(
                workspace_id=ws.id,
                dataset_id=dataset.id,
                name=sc_name,
                scenario_type=sc_type,
                description=sc_desc,
                parameters=sc_params.model_dump(),
                results=res,
                created_by=admin_user.id if admin_user else None,
            )
        )

    push_notification(
        db,
        ws.id,
        title="Demo Enterprise Workspace Ready",
        message="RevenueIQ loaded an 18-month labelled demonstration dataset with live analytics, ML forecasting, leakage detection, and anomaly scans.",
        severity="success",
        category="system",
        link="/overview",
    )
    push_notification(
        db,
        ws.id,
        title="Revenue Leakage Scan Pending Review",
        message="Automated audit detected excessive discounts, payment discrepancies, and suspected duplicate transactions awaiting executive review.",
        severity="warning",
        category="leakage",
        link="/leakage",
    )
    log_audit(
        db,
        ws.id,
        action="workspace.seeded",
        user_email="system",
        resource_type="dataset",
        resource_id=dataset.id,
        details={"rows": dataset.row_count, "customers": dataset.customer_count, "is_demo": True},
    )
    db.commit()

    # Run automated intelligence scanners on seeded dataset
    from app.services.leakage_service import run_leakage_scan
    from app.services.anomaly_service import run_anomaly_scan
    from app.services.recommendation_service import generate_recommendations

    run_leakage_scan(db, ws.id, dataset.id)
    run_anomaly_scan(db, ws.id, dataset.id)
    generate_recommendations(db, ws.id, dataset.id)

    # Save downloadable sample CSV
    sample_path = Path(BASE_DIR).parent / "sample_data" / "revenueiq_sample_dataset.csv"
    sample_path.parent.mkdir(parents=True, exist_ok=True)
    if sample_csv_rows and not sample_path.exists():
        with sample_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(sample_csv_rows[0].keys()))
            writer.writeheader()
            writer.writerows(sample_csv_rows)
