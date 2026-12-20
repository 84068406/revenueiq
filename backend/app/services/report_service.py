from __future__ import annotations

import csv
import io
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import openpyxl
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import sanitize_spreadsheet_cell
from app.models.entities import Dataset, ReportRecord, SavedScenario
from app.services.analytics_service import (
    get_executive_overview,
    get_profitability_analytics,
    get_revenue_analytics,
)
from app.services.customer_service import get_customer_intelligence
from app.services.forecast_service import get_latest_forecast
from app.services.leakage_service import get_leakage_report

settings = get_settings()


def _collect_report_data(
    db: Session,
    workspace_id: str,
    dataset: Dataset,
    report_type: str,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    region: Optional[str] = None,
    category: Optional[str] = None,
) -> Dict[str, Any]:
    title_map = {
        "executive_summary": "Executive Revenue Intelligence Summary",
        "monthly_revenue": "Monthly Revenue Analytics Report",
        "profitability": "Profitability & Margin Analysis Report",
        "customer_intelligence": "Customer Intelligence & RFM Report",
        "forecast": "Predictive Revenue Forecast Report",
        "revenue_leakage": "Revenue Leakage Audit Report",
        "scenario_comparison": "Business Scenario Comparison Report",
    }
    title = title_map.get(report_type, "RevenueIQ Analytics Report")
    sections: List[Dict[str, Any]] = []

    if report_type == "executive_summary":
        ov = get_executive_overview(db, workspace_id, dataset, start_date, end_date, region, category)
        k = ov.get("kpis", {})
        sections.append({
            "heading": "Executive KPI Snapshot",
            "headers": ["Metric", "Value"],
            "rows": [
                ["Total Net Revenue", f"${k.get('total_revenue', 0):,.2f}"],
                ["Gross Profit", f"${k['gross_profit']:,.2f}" if k.get("gross_profit") is not None else "Unavailable (no cost data)"],
                ["Net Profit", f"${k['net_profit']:,.2f}" if k.get("net_profit") is not None else "Unavailable"],
                ["Net Margin %", f"{k['net_margin_pct']:.2f}%" if k.get("net_margin_pct") is not None else "Unavailable"],
                ["Total Orders", f"{k.get('total_orders', 0):,}"],
                ["Average Order Value", f"${k.get('avg_order_value', 0):,.2f}"],
                ["Active Customers", f"{k.get('active_customers', 0):,}"],
                ["Retention Rate", f"{k.get('retention_rate_pct', 0):.2f}%"],
                ["Refund Rate", f"{k.get('refund_rate_pct', 0):.2f}%"],
                ["Open Revenue Leakage", f"${k.get('revenue_leakage', 0):,.2f}"],
            ],
        })
        sections.append({
            "heading": "Top Regions",
            "headers": ["Region", "Revenue", "Orders", "Share %"],
            "rows": [[r["region"], f"${r['revenue']:,.2f}", r["orders"], f"{r['share_pct']}%"] for r in ov.get("by_region", [])],
        })
        sections.append({
            "heading": "Automated Insights",
            "headers": ["Finding", "Details"],
            "rows": [[i["title"], i["detail"]] for i in ov.get("insights", [])],
        })

    elif report_type == "monthly_revenue":
        rev = get_revenue_analytics(db, workspace_id, dataset, "monthly", start_date, end_date, region, category)
        sections.append({
            "heading": "Monthly Revenue Series",
            "headers": ["Month", "Net Revenue", "Gross Sales", "Discounts", "Refunds", "Orders", "Growth %"],
            "rows": [
                [r["period"], f"${r['revenue']:,.2f}", f"${r['gross']:,.2f}", f"${r['discounts']:,.2f}", f"${r['refunds']:,.2f}", r["orders"], f"{r['growth_pct']}%"]
                for r in rev.get("series", [])
            ],
        })

    elif report_type == "profitability":
        pf = get_profitability_analytics(db, workspace_id, dataset, start_date, end_date, region, category)
        sections.append({
            "heading": "Product Profitability Breakdown",
            "headers": ["Product", "Category", "Revenue", "COGS", "Gross Profit", "Margin %"],
            "rows": [
                [p["name"], p["category"], f"${p['revenue']:,.2f}", f"${p['cogs']:,.2f}", f"${p['gross_profit']:,.2f}", f"{p['margin_pct']}%"]
                for p in pf.get("product_profitability", [])
            ],
        })

    elif report_type == "customer_intelligence":
        cu = get_customer_intelligence(db, workspace_id, dataset)
        sections.append({
            "heading": "RFM Segment Summary",
            "headers": ["Segment", "Customers", "Revenue", "Share %", "Avg CLV"],
            "rows": [
                [s["segment"], s["customers"], f"${s['revenue']:,.2f}", f"{s['share_pct']}%", f"${s['avg_clv']:,.2f}"]
                for s in cu.get("segments", [])
            ],
        })

    elif report_type == "forecast":
        fc = get_latest_forecast(db, workspace_id, dataset, target="revenue", horizon_days=90)
        s = fc.get("summary", {})
        sections.append({
            "heading": f"Selected Model: {fc.get('selected_model', 'N/A')}",
            "headers": ["Metric", "Value"],
            "rows": [
                ["Horizon (Days)", fc.get("horizon_days", 90)],
                ["Projected Revenue", f"${s.get('projected_total', 0):,.2f}"],
                ["80% Lower Bound", f"${s.get('lower_bound', 0):,.2f}"],
                ["80% Upper Bound", f"${s.get('upper_bound', 0):,.2f}"],
                ["Implied Growth %", f"{s.get('implied_growth_pct', 0):.2f}%"],
            ],
        })
        sections.append({
            "heading": "Model Evaluation Comparison",
            "headers": ["Model", "MAE", "RMSE", "WAPE %", "MAPE %", "R2"],
            "rows": [
                [m["model"], m["mae"], m["rmse"], f"{m['wape']}%", f"{m['mape']}%", m["r2"]]
                for m in fc.get("model_comparison", [])
            ],
        })

    elif report_type == "revenue_leakage":
        lk = get_leakage_report(db, workspace_id, dataset)
        sections.append({
            "heading": "Revenue Leakage Findings",
            "headers": ["Order ID", "Category", "Type", "Severity", "Est. Impact", "Status"],
            "rows": [
                [f["external_order_id"], f["category"], f["confidence_type"], f["severity"], f"${f['estimated_amount']:,.2f}", f["status"]]
                for f in lk.get("findings", [])[:60]
            ],
        })

    elif report_type == "scenario_comparison":
        scenarios = db.query(SavedScenario).filter(SavedScenario.workspace_id == workspace_id, SavedScenario.dataset_id == dataset.id).all()
        sections.append({
            "heading": "Saved Business Scenarios",
            "headers": ["Scenario", "Type", "Projected Rev", "Expenses", "Net Profit", "Margin %"],
            "rows": [
                [
                    sc.name,
                    sc.scenario_type,
                    f"${sc.results.get('projected', {}).get('revenue', 0):,.2f}",
                    f"${sc.results.get('projected', {}).get('expenses', 0):,.2f}",
                    f"${sc.results.get('projected', {}).get('net_profit', 0):,.2f}",
                    f"{sc.results.get('projected', {}).get('profit_margin_pct', 0):.2f}%",
                ]
                for sc in scenarios
            ],
        })

    return {"title": title, "dataset_name": dataset.name, "sections": sections}


def _write_csv(payload: Dict[str, Any], out_path: Path) -> None:
    with out_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow([sanitize_spreadsheet_cell(payload["title"])])
        w.writerow([sanitize_spreadsheet_cell(f"Dataset: {payload['dataset_name']}"), sanitize_spreadsheet_cell(f"Generated: {datetime.now(timezone.utc).isoformat()}")])
        w.writerow([])
        for sec in payload["sections"]:
            w.writerow([sanitize_spreadsheet_cell(sec["heading"])])
            w.writerow([sanitize_spreadsheet_cell(h) for h in sec["headers"]])
            for r in sec["rows"]:
                w.writerow([sanitize_spreadsheet_cell(c) for c in r])
            w.writerow([])


def _write_xlsx(payload: Dict[str, Any], out_path: Path) -> None:
    wb = openpyxl.Workbook()
    default_ws = wb.active
    wb.remove(default_ws)
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    for i, sec in enumerate(payload["sections"]):
        title = sec["heading"][:30].replace("/", "-") or f"Sheet{i+1}"
        ws = wb.create_sheet(title=title)
        ws.append([sanitize_spreadsheet_cell(payload["title"])])
        ws.append([sanitize_spreadsheet_cell(f"Dataset: {payload['dataset_name']}"), sanitize_spreadsheet_cell(datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))])
        ws.append([])
        ws.append([sanitize_spreadsheet_cell(h) for h in sec["headers"]])
        for cell in ws[4]:
            cell.fill = header_fill
            cell.font = header_font
        for row in sec["rows"]:
            ws.append([sanitize_spreadsheet_cell(c) for c in row])
        for col_cells in ws.columns:
            max_len = max((len(str(c.value or "")) for c in col_cells), default=12)
            ws.column_dimensions[col_cells[0].column_letter].width = min(46, max(12, max_len + 3))
    wb.save(out_path)


def _write_pdf(payload: Dict[str, Any], out_path: Path) -> None:
    doc = SimpleDocTemplate(str(out_path), pagesize=letter, rightMargin=0.6 * inch, leftMargin=0.6 * inch, topMargin=0.6 * inch, bottomMargin=0.6 * inch)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("RQTitle", parent=styles["Heading1"], textColor=colors.HexColor("#0F172A"), fontSize=18, spaceAfter=6)
    sub_style = ParagraphStyle("RQSub", parent=styles["Normal"], textColor=colors.HexColor("#475569"), fontSize=9, spaceAfter=14)
    h2_style = ParagraphStyle("RQH2", parent=styles["Heading2"], textColor=colors.HexColor("#0284C7"), fontSize=12, spaceBefore=10, spaceAfter=6)

    story = [
        Paragraph(f"RevenueIQ — {payload['title']}", title_style),
        Paragraph(f"Dataset: {payload['dataset_name']} | Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} | Confidential Enterprise Report", sub_style),
    ]
    for sec in payload["sections"]:
        story.append(Paragraph(sec["heading"], h2_style))
        data = [sec["headers"]] + [[str(c) for c in r] for r in sec["rows"][:40]]
        t = Table(data, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 7),
            ("TOPPADDING", (0, 0), (-1, 0), 7),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        story.append(t)
        story.append(Spacer(1, 10))

    story.append(Spacer(1, 14))
    story.append(Paragraph("Designed & Developed by Shubham Pathak | RevenueIQ Enterprise Business Intelligence Platform", sub_style))
    doc.build(story)


def generate_report(
    db: Session,
    workspace_id: str,
    dataset: Dataset,
    user_id: Optional[str],
    report_type: str,
    file_format: str,
    custom_name: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    region: Optional[str] = None,
    category: Optional[str] = None,
) -> ReportRecord:
    payload = _collect_report_data(db, workspace_id, dataset, report_type, start_date, end_date, region, category)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    name = (custom_name or payload["title"]).strip()
    out_path = Path(settings.REPORT_DIR) / f"revenueiq_{report_type}_{stamp}.{file_format}"

    if file_format == "csv":
        _write_csv(payload, out_path)
    elif file_format == "xlsx":
        _write_xlsx(payload, out_path)
    else:
        _write_pdf(payload, out_path)

    rec = ReportRecord(
        workspace_id=workspace_id,
        dataset_id=dataset.id,
        name=name,
        report_type=report_type,
        file_format=file_format,
        file_path=str(out_path),
        file_size_bytes=out_path.stat().st_size if out_path.exists() else 0,
        filters_applied={
            "start_date": start_date.isoformat() if start_date else None,
            "end_date": end_date.isoformat() if end_date else None,
            "region": region,
            "category": category,
        },
        created_by=user_id,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec
