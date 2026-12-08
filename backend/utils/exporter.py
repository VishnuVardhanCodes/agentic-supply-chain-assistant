"""CSV export helpers for inventory snapshots and purchase orders."""

import csv
import io
from typing import Iterable

from database import PurchaseOrder, SKU


def export_inventory_csv(skus: Iterable[SKU]) -> str:
    """Serialize SKU inventory metrics and optimization parameters to CSV."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "sku_code",
            "name",
            "category",
            "warehouse",
            "supplier",
            "abc_class",
            "current_stock",
            "in_transit_stock",
            "reserved_stock",
            "safety_stock",
            "reorder_point",
            "eoq",
            "avg_daily_demand",
            "days_of_supply",
            "stock_status",
            "unit_cost",
            "selling_price",
        ]
    )
    for sku in skus:
        writer.writerow(
            [
                sku.sku_code,
                sku.name,
                sku.category,
                sku.warehouse,
                sku.supplier.name if sku.supplier else "",
                sku.abc_class,
                sku.current_stock,
                sku.in_transit_stock,
                sku.reserved_stock,
                sku.safety_stock,
                sku.reorder_point,
                sku.eoq,
                round(sku.avg_daily_demand, 2),
                round(sku.days_of_supply, 1),
                sku.stock_status,
                round(sku.unit_cost, 2),
                round(sku.selling_price, 2),
            ]
        )
    return output.getvalue()


def export_orders_csv(orders: Iterable[PurchaseOrder]) -> str:
    """Serialize HITL purchase orders to CSV for ERP import or audit."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "po_number",
            "sku_code",
            "sku_name",
            "supplier_name",
            "status",
            "urgency",
            "recommended_qty",
            "approved_qty",
            "unit_cost",
            "total_cost",
            "confidence_score",
            "expected_delivery_days",
            "reviewed_by",
            "created_at",
            "ai_rationale",
        ]
    )
    for po in orders:
        writer.writerow(
            [
                po.po_number,
                po.sku.sku_code if po.sku else "",
                po.sku.name if po.sku else "",
                po.supplier.name if po.supplier else "",
                po.status,
                po.urgency,
                po.recommended_qty,
                po.approved_qty if po.approved_qty is not None else "",
                round(po.unit_cost, 2),
                round(po.total_cost, 2),
                round(po.confidence_score, 3),
                po.expected_delivery_days,
                po.reviewed_by or "",
                po.created_at.isoformat() if po.created_at else "",
                po.ai_rationale,
            ]
        )
    return output.getvalue()
