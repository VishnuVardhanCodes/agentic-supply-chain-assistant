"""Deterministic enterprise data seeder: 50 SKUs, 12,000 sales rows, and 10 suppliers."""

import math
import random
from datetime import datetime, timedelta, timezone
from typing import Dict, List

from sqlalchemy.orm import Session

import config
from database import AgentLog, PurchaseOrder, SKU, SalesHistory, Supplier
from tools.forecaster import forecast_sku_demand
from tools.inventory_math import (
    calculate_eoq,
    calculate_reorder_point,
    calculate_safety_stock,
)


CATEGORIES = ["Electronics", "Perishables", "Apparel", "Industrial", "Home Goods"]

SUPPLIERS_DATA = [
    ("SUP-01", "Apex Semiconductor Supply", "Electronics", 54.0, 5, 15, 0.97),
    ("SUP-02", "Pacific Circuit Partners", "Electronics", 49.5, 9, 25, 0.91),
    ("SUP-03", "Nordic ColdChain Logistics", "Perishables", 14.5, 2, 20, 0.99),
    ("SUP-04", "FreshHarvest Direct Co.", "Perishables", 12.8, 4, 30, 0.92),
    ("SUP-05", "Vanguard Textile Mills", "Apparel", 22.0, 6, 25, 0.95),
    ("SUP-06", "Metro Loom & Stitch", "Apparel", 19.5, 10, 40, 0.88),
    ("SUP-07", "Rheinland Industrial GMBH", "Industrial", 68.0, 4, 10, 0.98),
    ("SUP-08", "Midwest Heavy Components", "Industrial", 62.0, 8, 20, 0.90),
    ("SUP-09", "Zenith Homeware Manufacturing", "Home Goods", 31.0, 5, 15, 0.96),
    ("SUP-10", "Atlas Living Goods Corp", "Home Goods", 27.5, 9, 30, 0.89),
]

SKU_NAMES_BY_CATEGORY = {
    "Electronics": [
        "EdgeAI Vision Module v4",
        "USB-C GaN 140W Power Adapter",
        "LoRaWAN Gateway Pro",
        "4K HDR Capture Interface",
        "Industrial NFC Reader Kit",
        "Smart PoE+ 8-Port Switch",
        "NVMe Thermal Enclosure",
        "BLE 5.3 Telemetry Beacon",
        "OLED Diagnostic Display 7in",
        "DIN-Rail Surge Protector",
    ],
    "Perishables": [
        "Cold-Pressed Organic Berry Mix",
        "Artisan Greek Yogurt Tub 1kg",
        "Vacuum-Sealed Atlantic Salmon",
        "Hydroponic Baby Spinach Pack",
        "Plant-Based Oat Barista Milk",
        "Probiotic Kombucha 12-Pack",
        "Fresh Mozzarella Curd Block",
        "Cold-Chain Gel Ice Brick",
        "Organic Avocados Crate (24ct)",
        "Artisanal Sourdough Loaf Box",
    ],
    "Apparel": [
        "Merino Thermal Base Layer",
        "Waterproof Ripstop Shell Jacket",
        "Seamless Compression Leggings",
        "Heavyweight Organic Hoodie",
        "Reflective Running Vest Pro",
        "Breathable Workwear Polo",
        "Reinforced Cargo Utility Pant",
        "All-Weather Hiking Sock 3pk",
        "UV50+ Trail Sun Hat",
        "Insulated Fleece Zip Pullover",
    ],
    "Industrial": [
        "IP67 Vibration MEMS Sensor",
        "Brushless Servo Actuator 24V",
        "Stainless Pneumatic Manifold",
        "High-Torque Planetary Gearbox",
        "Laser Distance Ranger 50m",
        "PT1000 Cryo Temp Probe",
        "CNC Carbide Endmill Set",
        "Hydraulic Pressure Transducer",
        "DIN-Rail 24V 10A PSU",
        "Shielded EtherCAT Patch 5m",
    ],
    "Home Goods": [
        "HEPA-13 Smart Air Purifier",
        "Matter Wi-Fi Dimmer Switch",
        "Borosilicate Glass Carafe Set",
        "Bamboo Drawer Organizer Kit",
        "Acoustic Felt Wall Panel 6pk",
        "Ceramic Pour-Over Kettle",
        "Memory Foam Lumbar Cushion",
        "Ultrasonic Essential Diffuser",
        "Stainless Compost Bin 5L",
        "Smart Leak & Freeze Detector",
    ],
}


def seed_demo_data(db: Session, force_reset: bool = False) -> Dict[str, int]:
    """
    Seed SQLite with 10 suppliers, 50 SKUs (~14 Critical/Low Stock), and 12,000 sales rows (240d x 50 SKUs).
    """
    if not force_reset and db.query(SKU).count() > 0:
        return {
            "suppliers": db.query(Supplier).count(),
            "skus": db.query(SKU).count(),
            "sales_history": db.query(SalesHistory).count(),
            "purchase_orders": db.query(PurchaseOrder).count(),
        }

    if force_reset:
        db.query(AgentLog).delete()
        db.query(PurchaseOrder).delete()
        db.query(SalesHistory).delete()
        db.query(SKU).delete()
        db.query(Supplier).delete()
        db.commit()

    rng = random.Random(42)

    # 1. Seed 10 Suppliers
    supplier_objs: List[Supplier] = []
    for sup_id, name, cat, price, lt, moq, rel in SUPPLIERS_DATA:
        supplier_objs.append(
            Supplier(
                supplier_id=sup_id,
                name=name,
                category=cat,
                unit_price=price,
                lead_time=lt,
                moq=moq,
                reliability_score=rel,
            )
        )
    db.bulk_save_objects(supplier_objs)
    db.flush()

    today = datetime.now(timezone.utc).date()
    sales_rows: List[Dict[str, object]] = []
    sku_objs: List[SKU] = []

    critical_count = 0
    low_count = 0
    sku_counter = 1

    # Indices selected to start CRITICAL (8 SKUs) or LOW_STOCK (6 SKUs) = 14 SKUs needing replenishment
    critical_indices = {1, 4, 11, 16, 22, 29, 34, 41}
    low_indices = {2, 8, 13, 25, 37, 46}

    for cat in CATEGORIES:
        cat_suppliers = [s for s in SUPPLIERS_DATA if s[2] == cat]
        primary_sup = cat_suppliers[0]

        for item_name in SKU_NAMES_BY_CATEGORY[cat]:
            sku_id = f"SKU-{sku_counter:03d}"
            base_demand = rng.uniform(5.5, 16.0)
            lead_time = int(primary_sup[4])
            unit_cost = round(primary_sup[3] * rng.uniform(0.75, 1.35), 2)
            holding_cost = round(max(0.8, unit_cost * 0.08), 2)
            shortage_cost = round(max(8.0, unit_cost * 0.48), 2)
            trend_slope = rng.uniform(-0.001, 0.002)

            # Generate 240 days of historical sales
            daily_quantities: List[int] = []
            for day_offset in range(240):
                sale_dt = (today - timedelta(days=239 - day_offset)).isoformat()
                weekday = (today - timedelta(days=239 - day_offset)).weekday()
                seasonal = 1.15 if weekday in (4, 5) else 0.90 if weekday == 6 else 1.0
                trend = max(0.65, 1.0 + trend_slope * (day_offset - 120))
                qty = max(1, int(round(base_demand * seasonal * trend * rng.gauss(1.0, 0.20))))
                daily_quantities.append(qty)
                sales_rows.append(
                    {
                        "sku_id": sku_id,
                        "sale_date": sale_dt,
                        "quantity_sold": qty,
                    }
                )

            fc = forecast_sku_demand(daily_quantities[-60:], horizon=7)
            mu_d = fc["mu_d"]
            sigma_d = fc["sigma_d"]
            ss = calculate_safety_stock(sigma_d, lead_time, z=config.DEFAULT_Z)
            rop = calculate_reorder_point(mu_d, lead_time, ss)
            eoq = calculate_eoq(mu_d * 365.0, ordering_cost=55.0, holding_cost=holding_cost)

            if sku_counter in critical_indices:
                on_hand = max(2, int(round(rop * rng.uniform(0.18, 0.42))))
                incoming = 0
                backlog = rng.randint(2, 12)
                status = "CRITICAL"
                critical_count += 1
            elif sku_counter in low_indices:
                on_hand = max(ss + 2, int(round(rop * rng.uniform(0.68, 0.92))))
                incoming = rng.choice([0, 10])
                backlog = 0
                status = "LOW_STOCK"
                low_count += 1
            else:
                on_hand = min(135, int(round(rop + rng.uniform(18, 55))))
                incoming = 0
                backlog = 0
                status = "HEALTHY"

            sku_objs.append(
                SKU(
                    sku_id=sku_id,
                    name=item_name,
                    category=cat,
                    on_hand_stock=on_hand,
                    incoming_stock=incoming,
                    backlog=backlog,
                    lead_time=lead_time,
                    unit_cost=unit_cost,
                    holding_cost=holding_cost,
                    shortage_cost=shortage_cost,
                    mu_d=mu_d,
                    sigma_d=sigma_d,
                    safety_stock=ss,
                    rop=rop,
                    eoq=eoq,
                    status=status,
                )
            )
            sku_counter += 1

    db.bulk_save_objects(sku_objs)
    db.bulk_insert_mappings(SalesHistory, sales_rows)

    # Seed initial welcome audit log & 2 sample POs so HITL queue shows immediate context
    db.add(
        AgentLog(
            agent_name="SystemBootstrap",
            sku_id=None,
            message=(
                f"Initialized workspace with 50 SKUs ({critical_count} CRITICAL, {low_count} LOW_STOCK), "
                f"10 Suppliers, and {len(sales_rows):,} daily sales records."
            ),
        )
    )
    db.commit()

    return {
        "suppliers": len(supplier_objs),
        "skus": len(sku_objs),
        "sales_history": len(sales_rows),
        "purchase_orders": db.query(PurchaseOrder).count(),
    }
