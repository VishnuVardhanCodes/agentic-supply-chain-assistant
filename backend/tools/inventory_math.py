"""Deterministic inventory optimization equations and MARLIM capacity allocation."""

import math
from typing import Dict, List

import config


def calculate_safety_stock(sigma_d: float, lead_time: int, z: float = config.DEFAULT_Z) -> int:
    """Compute Safety Stock: SS = ceil(z * sigma_D * sqrt(L + 1))."""
    sigma = max(0.0, float(sigma_d))
    lt = max(1, int(lead_time))
    return int(math.ceil(float(z) * sigma * math.sqrt(lt + 1)))


def calculate_reorder_point(mu_d: float, lead_time: int, safety_stock: int) -> int:
    """Compute Reorder Point: ROP = ceil(mu_D * L + SS)."""
    demand = max(0.0, float(mu_d))
    lt = max(1, int(lead_time))
    return int(math.ceil(demand * lt + int(safety_stock)))


def calculate_eoq(annual_demand: float, ordering_cost: float, holding_cost: float) -> int:
    """Compute Economic Order Quantity: EOQ = ceil(sqrt(2 * D_annual * C_o / C_h))."""
    d_ann = max(1.0, float(annual_demand))
    c_o = max(1.0, float(ordering_cost))
    c_h = max(0.05, float(holding_cost))
    return int(math.ceil(math.sqrt((2.0 * d_ann * c_o) / c_h)))


def calculate_marlim_weighted_cost(
    order_qty: float,
    on_hand_after: float,
    backlog_next: float,
    ordering_cost: float,
    holding_cost: float,
    shortage_cost: float,
    alpha_o: float = config.ALPHA_O,
    alpha_h: float = config.ALPHA_H,
    alpha_s: float = config.ALPHA_S,
) -> float:
    """
    Compute MARLIM Weighted Cost:
    C_t = alpha_o * a_t * C_o + alpha_h * x_t * C_h + alpha_s * beta_{t+1} * C_s
    where a_t is normalized order indicator/units, x_t is ending stock, and beta_{t+1} is unmet backlog.
    """
    order_term = alpha_o * (1.0 if order_qty > 0 else 0.0) * float(ordering_cost)
    holding_term = alpha_h * max(0.0, float(on_hand_after)) * float(holding_cost)
    shortage_term = alpha_s * max(0.0, float(backlog_next)) * float(shortage_cost)
    return round(order_term + holding_term + shortage_term, 2)


def allocate_marlim_warehouse_capacity(
    current_total_stock: int,
    current_total_incoming: int,
    proposed_orders: List[Dict[str, object]],
    max_capacity: int = config.MAX_WAREHOUSE_CAPACITY,
) -> List[Dict[str, object]]:
    """
    Enforce MARLIM shared warehouse capacity (Lambda_k):
    Proportionally cap and allocate replenishment quantities weighted by item shortage penalty C_s^(i)
    whenever total stock + incoming + proposed replenishment exceeds max_capacity.
    """
    if not proposed_orders:
        return proposed_orders

    total_proposed = sum(int(o["quantity"]) for o in proposed_orders)
    available_headroom = max(0, int(max_capacity) - int(current_total_stock) - int(current_total_incoming))

    if total_proposed <= available_headroom:
        for o in proposed_orders:
            o["capacity_capped"] = False
        return proposed_orders

    if available_headroom <= 0:
        for o in proposed_orders:
            o["quantity"] = 0
            o["capacity_capped"] = True
        return proposed_orders

    # Weight headroom allocation by shortage_cost^(i) * requested_qty^(i)
    weights = [
        max(1.0, float(o.get("shortage_cost", 15.0))) * max(1, int(o["quantity"]))
        for o in proposed_orders
    ]
    total_weight = sum(weights) or 1.0

    allocated: List[int] = []
    for o, w in zip(proposed_orders, weights):
        share_qty = int(math.floor(available_headroom * (w / total_weight)))
        capped_qty = min(int(o["quantity"]), max(0, share_qty))
        allocated.append(capped_qty)

    # Distribute any remaining integer units to highest shortage-cost SKUs
    remainder = available_headroom - sum(allocated)
    order_priority = sorted(
        range(len(proposed_orders)),
        key=lambda idx: float(proposed_orders[idx].get("shortage_cost", 15.0)),
        reverse=True,
    )
    for idx in order_priority:
        if remainder <= 0:
            break
        requested = int(proposed_orders[idx]["quantity"])
        if allocated[idx] < requested:
            add_qty = min(remainder, requested - allocated[idx])
            allocated[idx] += add_qty
            remainder -= add_qty

    for o, new_qty in zip(proposed_orders, allocated):
        o["capacity_capped"] = new_qty < int(o["quantity"])
        o["quantity"] = new_qty

    return proposed_orders
