"""CSV and multi-section ReportLab PDF report exporters."""

import csv
import io
from datetime import datetime, timezone
from typing import Dict, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from database import AgentLog, PurchaseOrder, SKU


def _collect_report_data(db: Session) -> Dict[str, object]:
    skus: List[SKU] = db.query(SKU).order_by(SKU.sku_id).all()
    orders: List[PurchaseOrder] = db.query(PurchaseOrder).order_by(PurchaseOrder.created_at.desc()).all()
    logs: List[AgentLog] = db.query(AgentLog).order_by(AgentLog.timestamp.desc()).limit(25).all()

    total_value = sum(s.on_hand_stock * s.unit_cost for s in skus)
    critical = sum(1 for s in skus if s.status == "CRITICAL")
    low = sum(1 for s in skus if s.status == "LOW_STOCK")
    pending_pos = sum(1 for o in orders if o.status == "PENDING_APPROVAL")

    return {
        "skus": skus,
        "orders": orders,
        "logs": logs,
        "kpis": {
            "total_skus": len(skus),
            "total_inventory_value": round(total_value, 2),
            "critical_skus": critical,
            "low_stock_skus": low,
            "total_pos": len(orders),
            "pending_pos": pending_pos,
        },
    }


def generate_csv_report(db: Session) -> str:
    """Generate comprehensive CSV export with KPI summary, Purchase Orders, SKUs, and Agent Logs."""
    data = _collect_report_data(db)
    buf = io.StringIO()
    writer = csv.writer(buf)

    writer.writerow(["=== EXECUTIVE KPI SUMMARY ==="])
    for k, v in data["kpis"].items():
        writer.writerow([k, v])
    writer.writerow([])

    writer.writerow(["=== PURCHASE ORDER HISTORY ==="])
    writer.writerow([
        "po_id", "sku_id", "sku_name", "supplier_name", "runner_up_supplier",
        "quantity", "unit_cost", "total_cost", "expected_delivery", "status", "cot_rationale"
    ])
    for po in data["orders"]:
        writer.writerow([
            po.po_id, po.sku_id, po.sku_name, po.supplier_name, po.runner_up_supplier,
            po.quantity, po.unit_cost, po.total_cost, po.expected_delivery, po.status, po.cot_rationale
        ])
    writer.writerow([])

    writer.writerow(["=== SKU FORECASTS & POLICY PARAMETERS ==="])
    writer.writerow([
        "sku_id", "name", "category", "on_hand_stock", "incoming_stock", "backlog",
        "lead_time", "mu_d", "sigma_d", "safety_stock", "rop", "eoq", "status"
    ])
    for s in data["skus"]:
        writer.writerow([
            s.sku_id, s.name, s.category, s.on_hand_stock, s.incoming_stock, s.backlog,
            s.lead_time, s.mu_d, s.sigma_d, s.safety_stock, s.rop, s.eoq, s.status
        ])
    writer.writerow([])

    writer.writerow(["=== AGENT CHAIN-OF-THOUGHT LOGS ==="])
    writer.writerow(["timestamp", "agent_name", "sku_id", "message"])
    for log in data["logs"]:
        writer.writerow([log.timestamp.isoformat() if log.timestamp else "", log.agent_name, log.sku_id or "", log.message])

    return buf.getvalue()


def generate_pdf_report(db: Session) -> bytes:
    """Generate multi-section ReportLab PDF executive report."""
    data = _collect_report_data(db)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, topMargin=36, bottomMargin=36, leftMargin=36, rightMargin=36)
    styles = getSampleStyleSheet()
    elements: List[object] = []

    elements.append(Paragraph("AI-Powered Inventory & Supply Chain Executive Report", styles["Title"]))
    elements.append(
        Paragraph(f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}", styles["Normal"])
    )
    elements.append(Spacer(1, 14))

    # Section 1: KPI Summary
    elements.append(Paragraph("1. KPI Summary", styles["Heading2"]))
    kpis = data["kpis"]
    kpi_rows = [
        ["Metric", "Value", "Metric", "Value"],
        ["Total SKUs", str(kpis["total_skus"]), "Inventory Value", f"${kpis['total_inventory_value']:,.2f}"],
        ["Critical SKUs", str(kpis["critical_skus"]), "Low Stock SKUs", str(kpis["low_stock_skus"])],
        ["Total POs", str(kpis["total_pos"]), "Pending HITL POs", str(kpis["pending_pos"])],
    ]
    kpi_tbl = Table(kpi_rows, colWidths=[125, 125, 135, 135])
    kpi_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(kpi_tbl)
    elements.append(Spacer(1, 14))

    # Section 2: Purchase Order History
    elements.append(Paragraph("2. Purchase Order History (Latest 15)", styles["Heading2"]))
    po_rows = [["PO ID", "SKU", "Supplier", "Qty", "Total ($)", "Status"]]
    for po in data["orders"][:15]:
        po_rows.append([
            po.po_id,
            po.sku_id,
            po.supplier_name[:22],
            str(po.quantity),
            f"${po.total_cost:,.2f}",
            po.status,
        ])
    if len(po_rows) == 1:
        po_rows.append(["No POs generated yet", "-", "-", "-", "-", "-"])
    po_tbl = Table(po_rows, colWidths=[85, 65, 140, 45, 75, 110])
    po_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4f46e5")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    elements.append(po_tbl)
    elements.append(Spacer(1, 14))

    # Section 3: Priority SKU Forecasts
    elements.append(Paragraph("3. Priority SKU Forecasts & Policy Thresholds (Top 15)", styles["Heading2"]))
    priority_skus = sorted(data["skus"], key=lambda s: (s.status != "CRITICAL", s.status != "LOW_STOCK", s.on_hand_stock))[:15]
    sku_rows = [["SKU ID", "Name", "On Hand", "mu_d", "SS", "ROP", "EOQ", "Status"]]
    for s in priority_skus:
        sku_rows.append([
            s.sku_id,
            s.name[:24],
            str(s.on_hand_stock),
            f"{s.mu_d:.1f}",
            str(s.safety_stock),
            str(s.rop),
            str(s.eoq),
            s.status,
        ])
    sku_tbl = Table(sku_rows, colWidths=[60, 145, 50, 45, 40, 45, 45, 90])
    sku_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    elements.append(sku_tbl)
    elements.append(Spacer(1, 14))

    # Section 4: Agent Chain-of-Thought Audit Logs
    elements.append(Paragraph("4. Agent Chain-of-Thought Audit Logs (Latest 12)", styles["Heading2"]))
    for log in data["logs"][:12]:
        ts = log.timestamp.strftime("%Y-%m-%d %H:%M") if log.timestamp else ""
        sku_tag = f"[{log.sku_id}] " if log.sku_id else ""
        elements.append(Paragraph(f"<b>{ts} | {log.agent_name}</b> {sku_tag}: {log.message}", styles["Normal"]))
        elements.append(Spacer(1, 4))

    doc.build(elements)
    return buf.getvalue()
