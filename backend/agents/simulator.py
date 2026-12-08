"""What-If supply chain disruption and demand surge scenario simulator."""

import json
import math
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from agents.graph import _call_llm_text
from agents.prompts import SIMULATION_BRIEF_PROMPT
from database import SKU, SimulationRun
from schemas import SimulationRequest
from tools.inventory_math import InventoryMathEngine


class SupplyChainSimulator:
    """Runs deterministic stress-tests across SKUs and generates an executive risk brief."""

    @staticmethod
    def run_simulation(db: Session, req: SimulationRequest) -> Dict[str, Any]:
        query = db.query(SKU)
        if req.category_filter and req.category_filter != "ALL":
            query = query.filter(SKU.category == req.category_filter)
        skus = query.order_by(SKU.sku_code).all()

        sku_impacts: List[Dict[str, Any]] = []
        total_shortfall = 0
        total_buffer_spend = 0.0
        at_risk_count = 0

        for sku in skus:
            supplier = sku.supplier
            is_outage_supplier = bool(
                req.supplier_outage_code and supplier and supplier.code == req.supplier_outage_code
            )

            sim_demand = sku.avg_daily_demand * req.demand_multiplier
            extra_outage_delay = 14.0 if is_outage_supplier else 0.0
            sim_lead_time = max(1.0, sku.lead_time_days + req.lead_time_delta_days + extra_outage_delay)
            sim_lt_std = (supplier.lead_time_std_days if supplier else 1.5) + (3.0 if is_outage_supplier else 0.0)

            sim_metrics = InventoryMathEngine.compute_policy_metrics(
                current_stock=sku.current_stock,
                in_transit_stock=sku.in_transit_stock,
                reserved_stock=sku.reserved_stock,
                avg_daily_demand=sim_demand,
                demand_std_dev=sku.demand_std_dev * math.sqrt(req.demand_multiplier),
                lead_time_days=sim_lead_time,
                lead_time_std_days=sim_lt_std,
                unit_cost=sku.unit_cost,
                holding_cost_rate=sku.holding_cost_rate,
                ordering_cost=sku.ordering_cost,
                service_level_target=req.service_level_target,
                moq=sku.moq,
                shelf_life_days=sku.shelf_life_days,
            )

            sim_dos = round(max(0, sku.current_stock - sku.reserved_stock) / max(0.1, sim_demand), 1)
            shortfall = max(0, sim_metrics["reorder_point"] - sim_metrics["inventory_position"])
            buffer_qty = sim_metrics["recommended_order_qty"]
            est_cost = round(buffer_qty * sku.unit_cost, 2)

            if sim_dos < sim_lead_time * 0.6 or is_outage_supplier and sim_dos < sim_lead_time:
                risk_level = "CRITICAL"
                at_risk_count += 1
            elif shortfall > 0:
                risk_level = "ELEVATED"
                at_risk_count += 1
            else:
                risk_level = "RESILIENT"

            total_shortfall += shortfall
            total_buffer_spend += est_cost

            sku_impacts.append(
                {
                    "sku_code": sku.sku_code,
                    "name": sku.name,
                    "category": sku.category,
                    "current_stock": sku.current_stock,
                    "baseline_rop": sku.reorder_point,
                    "simulated_rop": sim_metrics["reorder_point"],
                    "baseline_safety_stock": sku.safety_stock,
                    "simulated_safety_stock": sim_metrics["safety_stock"],
                    "baseline_dos": sku.days_of_supply,
                    "simulated_dos": sim_dos,
                    "projected_shortfall_units": shortfall,
                    "recommended_buffer_order_qty": buffer_qty,
                    "estimated_order_cost": est_cost,
                    "risk_level": risk_level,
                }
            )

        # Sort highest risk / shortfall first
        sku_impacts.sort(key=lambda x: (x["risk_level"] != "CRITICAL", -x["projected_shortfall_units"]))

        budget_utilization_pct = (
            round((total_buffer_spend / req.budget_cap) * 100.0, 1) if req.budget_cap else None
        )
        budget_exceeded = bool(req.budget_cap and total_buffer_spend > req.budget_cap)

        top_risks = ", ".join(
            f"{item['sku_code']} (-{item['projected_shortfall_units']}u)"
            for item in sku_impacts[:4]
            if item["projected_shortfall_units"] > 0
        ) or "None"

        llm_brief = _call_llm_text(
            "You provide executive supply chain risk simulation briefings.",
            SIMULATION_BRIEF_PROMPT.format(
                scenario_name=req.scenario_name,
                demand_multiplier=req.demand_multiplier,
                lead_time_delta_days=req.lead_time_delta_days,
                service_level_pct=round(req.service_level_target * 100, 1),
                supplier_outage=req.supplier_outage_code or "None",
                at_risk_count=at_risk_count,
                total_skus=len(skus),
                total_shortfall_units=total_shortfall,
                total_buffer_spend=total_buffer_spend,
                top_risk_skus=top_risks,
            ),
        )

        brief = llm_brief or (
            f"• **Exposure**: Under '{req.scenario_name}' ({req.demand_multiplier}x demand, "
            f"+{req.lead_time_delta_days}d lead time), **{at_risk_count} of {len(skus)} SKUs** face elevated or "
            f"critical stockout exposure totaling **{total_shortfall:,} shortfall units**.\n"
            f"• **Capital Impact**: Securing {req.service_level_target * 100:.1f}% service level requires "
            f"**${total_buffer_spend:,.2f}** in proactive buffer orders"
            + (
                f" (**{'EXCEEDS' if budget_exceeded else 'WITHIN'}** ${req.budget_cap:,.2f} budget cap at {budget_utilization_pct}%)."
                if req.budget_cap
                else "."
            )
            + f"\n• **Priority Action**: Prioritize immediate replenishment for {top_risks}."
        )

        aggregate_metrics = {
            "total_skus_evaluated": len(skus),
            "at_risk_skus": at_risk_count,
            "critical_skus": sum(1 for x in sku_impacts if x["risk_level"] == "CRITICAL"),
            "total_shortfall_units": total_shortfall,
            "total_buffer_spend": round(total_buffer_spend, 2),
            "budget_cap": req.budget_cap,
            "budget_utilization_pct": budget_utilization_pct,
            "budget_exceeded": budget_exceeded,
        }

        sim_record = SimulationRun(
            scenario_name=req.scenario_name,
            demand_multiplier=req.demand_multiplier,
            lead_time_delta_days=req.lead_time_delta_days,
            service_level_target=req.service_level_target,
            supplier_outage_code=req.supplier_outage_code,
            budget_cap=req.budget_cap,
            summary_json=json.dumps(aggregate_metrics),
        )
        db.add(sim_record)
        db.commit()
        db.refresh(sim_record)

        return {
            "simulation_id": sim_record.id,
            "scenario_name": req.scenario_name,
            "parameters": req.model_dump(),
            "aggregate_metrics": aggregate_metrics,
            "sku_impacts": sku_impacts,
            "ai_executive_brief": brief,
        }
