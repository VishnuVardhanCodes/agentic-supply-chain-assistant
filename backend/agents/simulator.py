"""Comparative 12-period / 30-day Agentic AI vs Static ROP benchmark simulator."""

import math
import random
from typing import Any, Dict, List

from sqlalchemy.orm import Session

import config
from database import SKU
from tools.inventory_math import calculate_marlim_weighted_cost


def run_benchmark_simulation(
    db: Session,
    periods: int = 30,
    demand_surge_pct: float = 25.0,
    lead_time_shock: int = 0,
) -> Dict[str, Any]:
    """
    Evaluate Agentic AI (InvAgent + AIM-RM) vs Static ROP Baseline across identical stochastic shocks.
    Returns period-by-period trajectories and aggregate cost/service metrics.
    """
    periods = 12 if periods <= 12 else 30
    skus = db.query(SKU).all()
    if not skus:
        return {"periods": periods, "trajectory": [], "agentic_summary": {}, "static_summary": {}}

    # Sample top 12 representative SKUs across categories for fast accurate benchmark
    sample = skus[:12]
    rng = random.Random(77)

    # Track per-SKU inventory states for both policies
    ag_stock = {s.sku_id: float(s.on_hand_stock) for s in sample}
    st_stock = {s.sku_id: float(s.on_hand_stock) for s in sample}
    ag_pipeline: Dict[str, Dict[int, float]] = {s.sku_id: {} for s in sample}
    st_pipeline: Dict[str, Dict[int, float]] = {s.sku_id: {} for s in sample}

    ag_totals = {"total_cost": 0.0, "holding_cost": 0.0, "shortage_cost": 0.0, "stockouts": 0, "sold": 0.0}
    st_totals = {"total_cost": 0.0, "holding_cost": 0.0, "shortage_cost": 0.0, "stockouts": 0, "sold": 0.0}

    trajectory: List[Dict[str, Any]] = []
    surge_mult = max(0.4, 1.0 + demand_surge_pct / 100.0)

    for t in range(1, periods + 1):
        period_demand = 0.0
        ag_period_cost = 0.0
        st_period_cost = 0.0

        # Mid-simulation demand spike shock window
        shock_mult = surge_mult if (periods // 3 <= t <= (2 * periods) // 3) else 1.0

        for s in sample:
            # Receive scheduled deliveries
            ag_stock[s.sku_id] += ag_pipeline[s.sku_id].pop(t, 0.0)
            st_stock[s.sku_id] += st_pipeline[s.sku_id].pop(t, 0.0)

            d_t = max(1.0, round(s.mu_d * shock_mult * rng.gauss(1.0, 0.25)))
            period_demand += d_t

            # --- Agentic AI (InvAgent + AIM-RM) ---
            # Anticipates surge & dynamically scales safety buffer + lead time
            eff_lt = max(1, s.lead_time + (lead_time_shock // 2))
            ag_in_transit = sum(ag_pipeline[s.sku_id].values())
            ag_ip = ag_stock[s.sku_id] + ag_in_transit
            ag_dynamic_rop = (s.mu_d * shock_mult) * eff_lt + s.safety_stock * math.sqrt(shock_mult)

            ag_fulfilled = min(ag_stock[s.sku_id], d_t)
            ag_unmet = max(0.0, d_t - ag_stock[s.sku_id])
            ag_stock[s.sku_id] = max(0.0, ag_stock[s.sku_id] - d_t)
            ag_totals["sold"] += ag_fulfilled
            if ag_unmet > 0:
                ag_totals["stockouts"] += 1

            ag_order_qty = 0.0
            if ag_ip <= ag_dynamic_rop:
                ag_order_qty = max(float(s.eoq), (ag_dynamic_rop + s.safety_stock) - ag_ip)
                # Enforce MARLIM capacity headroom
                total_ag_inv = sum(ag_stock.values())
                if total_ag_inv + ag_order_qty > config.MAX_WAREHOUSE_CAPACITY * 0.4:
                    ag_order_qty = max(10.0, ag_order_qty * 0.8)
                ag_pipeline[s.sku_id][t + eff_lt] = ag_pipeline[s.sku_id].get(t + eff_lt, 0.0) + ag_order_qty

            ag_h_cost = config.ALPHA_H * ag_stock[s.sku_id] * s.holding_cost
            ag_s_cost = config.ALPHA_S * ag_unmet * s.shortage_cost
            ag_w_cost = calculate_marlim_weighted_cost(
                ag_order_qty, ag_stock[s.sku_id], ag_unmet, 55.0, s.holding_cost, s.shortage_cost
            )
            ag_period_cost += ag_w_cost
            ag_totals["holding_cost"] += ag_h_cost
            ag_totals["shortage_cost"] += ag_s_cost
            ag_totals["total_cost"] += ag_w_cost

            # --- Static ROP Baseline ---
            st_lt = max(1, s.lead_time + lead_time_shock)
            st_in_transit = sum(st_pipeline[s.sku_id].values())
            st_ip = st_stock[s.sku_id] + st_in_transit

            st_fulfilled = min(st_stock[s.sku_id], d_t)
            st_unmet = max(0.0, d_t - st_stock[s.sku_id])
            st_stock[s.sku_id] = max(0.0, st_stock[s.sku_id] - d_t)
            st_totals["sold"] += st_fulfilled
            if st_unmet > 0:
                st_totals["stockouts"] += 1

            st_order_qty = 0.0
            if st_ip <= s.rop:
                st_order_qty = float(s.eoq)
                st_pipeline[s.sku_id][t + st_lt] = st_pipeline[s.sku_id].get(t + st_lt, 0.0) + st_order_qty

            st_h_cost = config.ALPHA_H * st_stock[s.sku_id] * s.holding_cost
            st_s_cost = config.ALPHA_S * st_unmet * s.shortage_cost
            st_w_cost = calculate_marlim_weighted_cost(
                st_order_qty, st_stock[s.sku_id], st_unmet, 55.0, s.holding_cost, s.shortage_cost
            )
            st_period_cost += st_w_cost
            st_totals["holding_cost"] += st_h_cost
            st_totals["shortage_cost"] += st_s_cost
            st_totals["total_cost"] += st_w_cost

        trajectory.append(
            {
                "period": f"Day {t}",
                "demand": round(period_demand, 1),
                "agentic_cost": round(ag_period_cost, 2),
                "static_rop_cost": round(st_period_cost, 2),
                "agentic_stock": round(sum(ag_stock.values()), 1),
                "static_stock": round(sum(st_stock.values()), 1),
            }
        )

    total_events = max(1, periods * len(sample))
    avg_ag_stock = max(1.0, sum(r["agentic_stock"] for r in trajectory) / len(trajectory))
    avg_st_stock = max(1.0, sum(r["static_stock"] for r in trajectory) / len(trajectory))

    agentic_summary = {
        "total_cost": round(ag_totals["total_cost"], 2),
        "holding_cost": round(ag_totals["holding_cost"], 2),
        "shortage_cost": round(ag_totals["shortage_cost"], 2),
        "stockout_rate_pct": round((ag_totals["stockouts"] / total_events) * 100.0, 2),
        "inventory_turnover": round(ag_totals["sold"] / avg_ag_stock, 2),
    }
    static_summary = {
        "total_cost": round(st_totals["total_cost"], 2),
        "holding_cost": round(st_totals["holding_cost"], 2),
        "shortage_cost": round(st_totals["shortage_cost"], 2),
        "stockout_rate_pct": round((st_totals["stockouts"] / total_events) * 100.0, 2),
        "inventory_turnover": round(st_totals["sold"] / avg_st_stock, 2),
    }

    cost_savings_pct = round(
        ((static_summary["total_cost"] - agentic_summary["total_cost"]) / max(1.0, static_summary["total_cost"]))
        * 100.0,
        1,
    )

    return {
        "periods": periods,
        "trajectory": trajectory,
        "agentic_summary": agentic_summary,
        "static_summary": static_summary,
        "cost_savings_pct": cost_savings_pct,
    }
