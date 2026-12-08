"""Deterministic supply chain & inventory optimization mathematics."""

import math
from datetime import datetime, timedelta
from typing import Any, Dict, Optional


# Standard normal Z-scores for common target service levels
_Z_TABLE = [
    (0.80, 0.8416),
    (0.85, 1.0364),
    (0.90, 1.2816),
    (0.92, 1.4051),
    (0.95, 1.6449),
    (0.97, 1.8808),
    (0.98, 2.0537),
    (0.99, 2.3263),
    (0.995, 2.5758),
    (0.999, 3.0902),
]


class InventoryMathEngine:
    """Computes Safety Stock, Reorder Point, EOQ, Days of Supply, and PO Quantities."""

    @staticmethod
    def service_level_to_z(service_level: float) -> float:
        """Interpolate normal inverse CDF (Z-score) for a given target service level."""
        sl = max(0.80, min(0.999, float(service_level)))
        for idx in range(len(_Z_TABLE) - 1):
            p0, z0 = _Z_TABLE[idx]
            p1, z1 = _Z_TABLE[idx + 1]
            if p0 <= sl <= p1:
                ratio = (sl - p0) / (p1 - p0)
                return round(z0 + ratio * (z1 - z0), 4)
        return 1.6449

    @classmethod
    def compute_policy_metrics(
        cls,
        current_stock: int,
        in_transit_stock: int,
        reserved_stock: int,
        avg_daily_demand: float,
        demand_std_dev: float,
        lead_time_days: float,
        lead_time_std_days: float,
        unit_cost: float,
        holding_cost_rate: float,
        ordering_cost: float,
        service_level_target: float,
        moq: int,
        shelf_life_days: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Compute full probabilistic Safety Stock, ROP, EOQ, and recommended order qty."""
        demand = max(0.1, float(avg_daily_demand))
        sigma_d = max(0.1, float(demand_std_dev))
        lt = max(1.0, float(lead_time_days))
        sigma_lt = max(0.0, float(lead_time_std_days))
        z = cls.service_level_to_z(service_level_target)

        # Combined demand & lead-time uncertainty: Z * sqrt(LT * sigma_d^2 + d^2 * sigma_LT^2)
        combined_variance = (lt * (sigma_d ** 2)) + ((demand ** 2) * (sigma_lt ** 2))
        safety_stock = math.ceil(z * math.sqrt(max(0.0, combined_variance)))

        lead_time_demand = demand * lt
        reorder_point = math.ceil(lead_time_demand + safety_stock)

        # Economic Order Quantity: sqrt(2 * AnnualDemand * S / H)
        annual_demand = demand * 365.0
        annual_holding_cost = max(0.05, float(unit_cost) * float(holding_cost_rate))
        raw_eoq = math.sqrt((2.0 * annual_demand * float(ordering_cost)) / annual_holding_cost)
        eoq = max(int(moq), math.ceil(raw_eoq))

        # Cap EOQ by shelf life if SKU is perishable
        if shelf_life_days and shelf_life_days > 0:
            max_shelf_units = max(int(moq), math.floor(demand * shelf_life_days * 0.75))
            eoq = min(eoq, max_shelf_units)

        inventory_position = int(current_stock) + int(in_transit_stock) - int(reserved_stock)
        available_stock = max(0, int(current_stock) - int(reserved_stock))
        days_of_supply = round(available_stock / demand, 1)

        if available_stock <= 0 or days_of_supply <= max(2.0, lt * 0.35):
            stock_status = "CRITICAL"
        elif inventory_position <= reorder_point:
            stock_status = "LOW"
        elif days_of_supply > max(75.0, lt * 6.0):
            stock_status = "OVERSTOCK"
        else:
            stock_status = "HEALTHY"

        # Recommended replenishment quantity if inventory position is at or below ROP
        recommended_order_qty = 0
        if inventory_position <= reorder_point:
            deficit = reorder_point - inventory_position
            raw_order = max(eoq, deficit + safety_stock)
            # Round up to MOQ multiple
            moq_val = max(1, int(moq))
            recommended_order_qty = math.ceil(raw_order / moq_val) * moq_val
            if shelf_life_days and shelf_life_days > 0:
                cap = max(moq_val, math.floor(demand * shelf_life_days * 0.8))
                recommended_order_qty = min(recommended_order_qty, cap)

        projected_stockout_date = None
        if available_stock / demand < 60:
            days_left = max(0, math.floor(available_stock / demand))
            projected_stockout_date = (datetime.utcnow().date() + timedelta(days=days_left)).isoformat()

        return {
            "z_score": z,
            "safety_stock": int(safety_stock),
            "lead_time_demand": round(lead_time_demand, 2),
            "reorder_point": int(reorder_point),
            "eoq": int(eoq),
            "inventory_position": int(inventory_position),
            "available_stock": int(available_stock),
            "days_of_supply": days_of_supply,
            "stock_status": stock_status,
            "recommended_order_qty": int(recommended_order_qty),
            "projected_stockout_date": projected_stockout_date,
        }
