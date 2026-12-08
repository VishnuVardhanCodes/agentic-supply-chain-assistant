"""Realistic synthetic enterprise supply chain data seeder."""

import json
import math
import random
from datetime import datetime, timedelta, timezone
from typing import Dict, List

from sqlalchemy.orm import Session

from database import AgentLog, PurchaseOrder, SKU, SalesRecord, Supplier
from tools.inventory_math import InventoryMathEngine
from tools.vector_memory import SupplyChainVectorMemory


SUPPLIER_CATALOG = [
    {
        "code": "SUP-SZ-01",
        "name": "Shenzhen Apex Components",
        "region": "Asia-Pacific (Shenzhen)",
        "contact_email": "procurement@apex-sz.example.com",
        "avg_lead_time_days": 14.0,
        "lead_time_std_days": 3.2,
        "reliability_score": 0.89,
        "on_time_rate": 0.86,
        "payment_terms": "Net 45",
    },
    {
        "code": "SUP-DE-02",
        "name": "Rheinland Precision GmbH",
        "region": "Europe (Stuttgart)",
        "contact_email": "orders@rheinland-precision.example.com",
        "avg_lead_time_days": 9.0,
        "lead_time_std_days": 1.2,
        "reliability_score": 0.97,
        "on_time_rate": 0.96,
        "payment_terms": "Net 30",
    },
    {
        "code": "SUP-US-03",
        "name": "Midwest Industrial Supply Co.",
        "region": "North America (Chicago)",
        "contact_email": "dispatch@midwest-supply.example.com",
        "avg_lead_time_days": 4.0,
        "lead_time_std_days": 0.8,
        "reliability_score": 0.98,
        "on_time_rate": 0.97,
        "payment_terms": "Net 30",
    },
    {
        "code": "SUP-JP-04",
        "name": "Osaka MicroSystems Ltd.",
        "region": "Asia-Pacific (Osaka)",
        "contact_email": "global-sales@osaka-micro.example.com",
        "avg_lead_time_days": 11.0,
        "lead_time_std_days": 1.8,
        "reliability_score": 0.95,
        "on_time_rate": 0.94,
        "payment_terms": "Net 60",
    },
    {
        "code": "SUP-MX-05",
        "name": "Monterrey BioPack Solutions",
        "region": "North America (Monterrey)",
        "contact_email": "fulfillment@monterrey-biopack.example.com",
        "avg_lead_time_days": 5.5,
        "lead_time_std_days": 1.4,
        "reliability_score": 0.91,
        "on_time_rate": 0.90,
        "payment_terms": "Net 30",
    },
]

SKU_CATALOG = [
    # Critical / Low Stock SKUs for immediate HITL action
    ("SKU-EL-101", "EdgeAI Vision Controller v3", "Consumer Electronics", "US-East-DC", "SUP-SZ-01", 38, 0, 12, 145.0, 299.0, 0.98, 25, None, 14.5, 0.025),
    ("SKU-IO-201", "LoRaWAN Thermal Telemetry Node", "Industrial IoT", "US-East-DC", "SUP-JP-04", 54, 20, 8, 78.0, 169.0, 0.97, 20, None, 12.0, 0.020),
    ("SKU-CC-401", "CryoGel Phase-Change Pack (-20C)", "Cold-Chain Logistics", "EU-West-Hub", "SUP-MX-05", 110, 0, 25, 18.5, 42.0, 0.96, 50, 45, 28.0, 0.012),
    ("SKU-SH-301", "Matter Smart Breaker 40A", "Smart Home", "US-West-DC", "SUP-SZ-01", 85, 40, 15, 44.0, 98.0, 0.95, 30, None, 16.5, 0.018),
    ("SKU-IO-202", "DIN-Rail Industrial Switch 8P", "Industrial IoT", "EU-West-Hub", "SUP-DE-02", 42, 0, 5, 112.0, 245.0, 0.97, 15, None, 8.2, 0.010),

    # Healthy SKUs
    ("SKU-EL-102", "USB-C GaN 140W Power Brick", "Consumer Electronics", "US-East-DC", "SUP-SZ-01", 620, 100, 45, 22.0, 59.0, 0.95, 50, None, 24.0, 0.008),
    ("SKU-EL-103", "4K HDR Capture Dongle Pro", "Consumer Electronics", "US-West-DC", "SUP-JP-04", 310, 0, 18, 64.0, 149.0, 0.95, 20, None, 11.5, 0.005),
    ("SKU-SH-302", "mmWave Presence Radar Sensor", "Smart Home", "US-East-DC", "SUP-JP-04", 290, 50, 20, 29.0, 69.0, 0.94, 40, None, 13.0, 0.012),
    ("SKU-IO-203", "IP67 Vibration MEMS Accelerometer", "Industrial IoT", "EU-West-Hub", "SUP-DE-02", 195, 0, 10, 92.0, 210.0, 0.96, 15, None, 7.4, 0.004),
    ("SKU-PK-501", "Corrugated Thermal Mailer M", "Packaging", "US-East-DC", "SUP-US-03", 1450, 0, 120, 3.2, 7.5, 0.92, 200, None, 65.0, 0.003),
    ("SKU-PK-502", "ESD Anti-Static Shield Bag 100pk", "Packaging", "US-West-DC", "SUP-US-03", 980, 0, 60, 6.8, 16.0, 0.92, 100, None, 42.0, 0.002),
    ("SKU-CC-402", "NFC Single-Use Temp Logger", "Cold-Chain Logistics", "US-East-DC", "SUP-DE-02", 420, 60, 30, 12.0, 29.0, 0.96, 50, 180, 19.0, 0.007),

    # Overstock / Excess Working Capital SKUs
    ("SKU-SH-303", "Zigbee Door Contact Sensor Lite", "Smart Home", "US-West-DC", "SUP-SZ-01", 1850, 0, 25, 8.5, 24.0, 0.90, 100, None, 14.0, -0.006),
    ("SKU-PK-503", "Biodegradable Void Fill Roll", "Packaging", "EU-West-Hub", "SUP-MX-05", 1320, 0, 40, 11.0, 26.0, 0.90, 60, None, 10.5, -0.004),
    ("SKU-EL-104", "Braided Thunderbolt 4 Cable 2m", "Consumer Electronics", "US-East-DC", "SUP-US-03", 2100, 0, 50, 14.0, 39.0, 0.93, 50, None, 18.0, 0.001),
    ("SKU-CC-403", "Insulated EPS Pallet Liner", "Cold-Chain Logistics", "US-West-DC", "SUP-MX-05", 740, 0, 15, 24.0, 52.0, 0.93, 25, None, 6.5, -0.003),
]


def seed_database_if_empty(db: Session, force_reseed: bool = False) -> Dict[str, int]:
    """Populate database with suppliers, SKUs, 90-day demand history, POs, and logs."""
    if not force_reseed and db.query(SKU).count() > 0:
        return {
            "suppliers": db.query(Supplier).count(),
            "skus": db.query(SKU).count(),
            "orders": db.query(PurchaseOrder).count(),
        }

    if force_reseed:
        db.query(AgentLog).delete()
        db.query(PurchaseOrder).delete()
        db.query(SalesRecord).delete()
        db.query(SKU).delete()
        db.query(Supplier).delete()
        db.commit()

    rng = random.Random(42)
    supplier_map: Dict[str, Supplier] = {}

    for s_data in SUPPLIER_CATALOG:
        sup = Supplier(**s_data)
        db.add(sup)
        db.flush()
        supplier_map[sup.code] = sup

    today = datetime.now(timezone.utc).date()
    sku_objects: List[SKU] = []
    annual_revenues: List[tuple[SKU, float]] = []

    for row in SKU_CATALOG:
        (
            sku_code,
            name,
            category,
            warehouse,
            sup_code,
            current_stock,
            in_transit,
            reserved,
            unit_cost,
            selling_price,
            sl_target,
            moq,
            shelf_life,
            base_demand,
            daily_trend,
        ) = row

        supplier = supplier_map[sup_code]

        sku = SKU(
            sku_code=sku_code,
            name=name,
            category=category,
            warehouse=warehouse,
            supplier_id=supplier.id,
            current_stock=current_stock,
            in_transit_stock=in_transit,
            reserved_stock=reserved,
            unit_cost=unit_cost,
            selling_price=selling_price,
            holding_cost_rate=0.22,
            ordering_cost=75.0,
            lead_time_days=supplier.avg_lead_time_days,
            service_level_target=sl_target,
            moq=moq,
            shelf_life_days=shelf_life,
        )
        db.add(sku)
        db.flush()

        # Generate 90 days of realistic sales history
        daily_sales: List[int] = []
        for day_idx in range(90):
            date_val = (today - timedelta(days=89 - day_idx)).isoformat()
            weekday = (today - timedelta(days=89 - day_idx)).weekday()
            weekday_mult = 1.18 if weekday in (4, 5) else 0.88 if weekday == 6 else 1.0
            trend_mult = max(0.55, 1.0 + daily_trend * (day_idx - 45))
            promo_flag = day_idx in (22, 23, 55, 56, 78)
            promo_mult = 1.55 if promo_flag else 1.0
            noise = rng.gauss(1.0, 0.16)

            expected = base_demand * weekday_mult * trend_mult * promo_mult * noise
            units = max(0, int(round(expected)))

            # Simulate occasional censored stockout day on critical SKUs
            stockout_flag = current_stock < 90 and day_idx in (84, 87)
            if stockout_flag:
                units = max(0, int(units * 0.35))

            daily_sales.append(units)
            db.add(
                SalesRecord(
                    sku_id=sku.id,
                    date=date_val,
                    units_sold=units,
                    promo_flag=promo_flag,
                    stockout_flag=stockout_flag,
                    unit_price=selling_price * (0.9 if promo_flag else 1.0),
                )
            )

        mean_d = sum(daily_sales) / len(daily_sales)
        variance = sum((x - mean_d) ** 2 for x in daily_sales) / len(daily_sales)
        std_d = max(1.0, math.sqrt(variance))

        metrics = InventoryMathEngine.compute_policy_metrics(
            current_stock=current_stock,
            in_transit_stock=in_transit,
            reserved_stock=reserved,
            avg_daily_demand=mean_d,
            demand_std_dev=std_d,
            lead_time_days=supplier.avg_lead_time_days,
            lead_time_std_days=supplier.lead_time_std_days,
            unit_cost=unit_cost,
            holding_cost_rate=0.22,
            ordering_cost=75.0,
            service_level_target=sl_target,
            moq=moq,
            shelf_life_days=shelf_life,
        )

        sku.avg_daily_demand = round(mean_d, 2)
        sku.demand_std_dev = round(std_d, 2)
        sku.safety_stock = metrics["safety_stock"]
        sku.reorder_point = metrics["reorder_point"]
        sku.eoq = metrics["eoq"]
        sku.days_of_supply = metrics["days_of_supply"]
        sku.stock_status = metrics["stock_status"]

        sku_objects.append(sku)
        annual_revenues.append((sku, mean_d * 365.0 * selling_price))

    # ABC Pareto classification based on annual revenue contribution
    annual_revenues.sort(key=lambda pair: pair[1], reverse=True)
    total_rev = sum(rev for _, rev in annual_revenues) or 1.0
    cum_rev = 0.0
    for sku, rev in annual_revenues:
        cum_rev += rev
        share = cum_rev / total_rev
        if share <= 0.72:
            sku.abc_class = "A"
        elif share <= 0.92:
            sku.abc_class = "B"
        else:
            sku.abc_class = "C"

    db.flush()

    # Seed initial HITL purchase orders for critical/low SKUs
    po_idx = 1
    for sku in sku_objects:
        if sku.stock_status in ("CRITICAL", "LOW"):
            metrics = InventoryMathEngine.compute_policy_metrics(
                current_stock=sku.current_stock,
                in_transit_stock=sku.in_transit_stock,
                reserved_stock=sku.reserved_stock,
                avg_daily_demand=sku.avg_daily_demand,
                demand_std_dev=sku.demand_std_dev,
                lead_time_days=sku.lead_time_days,
                lead_time_std_days=sku.supplier.lead_time_std_days,
                unit_cost=sku.unit_cost,
                holding_cost_rate=sku.holding_cost_rate,
                ordering_cost=sku.ordering_cost,
                service_level_target=sku.service_level_target,
                moq=sku.moq,
                shelf_life_days=sku.shelf_life_days,
            )
            qty = max(sku.moq, metrics["recommended_order_qty"] or sku.eoq)
            total_cost = round(qty * sku.unit_cost, 2)
            flags = ["IMMEDIATE_STOCKOUT_RISK"] if sku.stock_status == "CRITICAL" else ["ROP_BREACH"]
            if total_cost >= 5000:
                flags.append("HIGH_VALUE_PO")
            if sku.shelf_life_days:
                flags.append("PERISHABLE_CAP_APPLIED")

            db.add(
                PurchaseOrder(
                    po_number=f"PO-{today.strftime('%Y%m')}-{po_idx:04d}",
                    sku_id=sku.id,
                    supplier_id=sku.supplier_id,
                    recommended_qty=qty,
                    unit_cost=sku.unit_cost,
                    total_cost=total_cost,
                    status="PENDING_APPROVAL",
                    urgency="CRITICAL" if sku.stock_status == "CRITICAL" else "HIGH",
                    confidence_score=0.91 if sku.stock_status == "CRITICAL" else 0.88,
                    expected_delivery_days=sku.lead_time_days,
                    ai_rationale=(
                        f"{sku.sku_code} has {sku.days_of_supply} days of supply ({sku.current_stock} on hand) "
                        f"against a {sku.reorder_point}-unit reorder point. Ordering {qty} units (${total_cost:,.2f}) "
                        f"from {sku.supplier.name} covers {sku.lead_time_days}d lead-time demand plus "
                        f"{sku.safety_stock} safety stock."
                    ),
                    risk_flags=json.dumps(flags),
                )
            )
            po_idx += 1

    # Seed baseline agent audit logs
    seed_run_id = f"run_{today.strftime('%Y%m%d')}_init01"
    seed_logs = [
        ("DataAuditorAgent", "clean_demand", "INFO", "SKU-EL-101", "Imputed 2 censored stockout days on SKU-EL-101; quality score 0.97."),
        ("DemandForecasterAgent", "forecast_30d", "INFO", None, "Computed 30-day Holt-Winters seasonal demand forecasts across 16 SKUs."),
        ("InventoryOptimizerAgent", "policy_alert", "WARN", "SKU-EL-101", "CRITICAL posture: 1.8 days of supply vs 14.0d supplier lead time."),
        ("ProcurementStrategistAgent", "stage_purchase_orders", "INFO", None, f"Staged {po_idx - 1} replenishment Purchase Orders for Human-in-the-Loop approval."),
    ]
    for agent_name, step, severity, sku_code, msg in seed_logs:
        db.add(
            AgentLog(
                run_id=seed_run_id,
                agent_name=agent_name,
                step=step,
                severity=severity,
                sku_code=sku_code,
                message=msg,
                details_json="{}",
            )
        )

    db.commit()

    memory = SupplyChainVectorMemory()
    memory.seed_defaults_if_empty()

    return {
        "suppliers": len(supplier_map),
        "skus": len(sku_objects),
        "orders": po_idx - 1,
    }
