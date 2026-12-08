"""LangGraph multi-agent orchestration pipeline and grounded AI Copilot."""

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from agents.prompts import COPILOT_SYSTEM_PROMPT, PROCUREMENT_RATIONALE_PROMPT
from agents.state import AgentStepLog, ProposedOrderItem, SupplyChainAgentState
from config import get_settings
from database import AgentLog, PurchaseOrder, SKU, SalesRecord, Supplier
from tools.forecaster import DemandForecaster
from tools.inventory_math import InventoryMathEngine
from tools.validator import DataValidator
from tools.vector_memory import SupplyChainVectorMemory


def _call_llm_text(system_prompt: str, user_prompt: str) -> Optional[str]:
    """Invoke OpenAI-compatible chat model when configured; otherwise return None cleanly."""
    settings = get_settings()
    if not settings.has_llm_key:
        return None
    try:
        from langchain_core.messages import HumanMessage, SystemMessage
        from langchain_openai import ChatOpenAI

        kwargs: Dict[str, Any] = {
            "model": settings.OPENAI_MODEL,
            "api_key": settings.OPENAI_API_KEY,
            "temperature": 0.2,
            "timeout": 15,
        }
        if settings.OPENAI_BASE_URL:
            kwargs["base_url"] = settings.OPENAI_BASE_URL

        llm = ChatOpenAI(**kwargs)
        resp = llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        content = str(resp.content).strip()
        return content or None
    except Exception:
        return None


class SupplyChainAgentOrchestrator:
    """Four-node LangGraph workflow: DataAuditor -> Forecaster -> Optimizer -> Strategist."""

    def __init__(self) -> None:
        self.memory = SupplyChainVectorMemory()
        self.memory.seed_defaults_if_empty()
        self.settings = get_settings()
        self.graph = self._build_graph()

    def _build_graph(self):
        builder = StateGraph(SupplyChainAgentState)
        builder.add_node("data_auditor", self._node_data_auditor)
        builder.add_node("demand_forecaster", self._node_demand_forecaster)
        builder.add_node("inventory_optimizer", self._node_inventory_optimizer)
        builder.add_node("procurement_strategist", self._node_procurement_strategist)

        builder.add_edge(START, "data_auditor")
        builder.add_edge("data_auditor", "demand_forecaster")
        builder.add_edge("demand_forecaster", "inventory_optimizer")
        builder.add_edge("inventory_optimizer", "procurement_strategist")
        builder.add_edge("procurement_strategist", END)
        return builder.compile()

    def _node_data_auditor(self, state: SupplyChainAgentState) -> Dict[str, Any]:
        validation_results: Dict[str, Dict[str, Any]] = {}
        logs: List[AgentStepLog] = list(state.get("logs", []))
        anomalies = 0

        for item in state["sku_inputs"]:
            sku_code = item["sku_code"]
            record_check = DataValidator.validate_sku_record(item)
            series_check = DataValidator.inspect_demand_series(
                item.get("units_sold", []), item.get("stockout_flags", [])
            )

            sku_anomalies = len(record_check["issues"]) + len(record_check["warnings"]) + series_check["anomaly_count"]
            if series_check["stockout_days"] > 0:
                sku_anomalies += 1

            anomalies += sku_anomalies
            validation_results[sku_code] = {
                "record_check": record_check,
                "series_check": series_check,
            }

            if not record_check["is_valid"] or record_check["warnings"]:
                logs.append(
                    {
                        "agent_name": "DataAuditorAgent",
                        "step": "validate_sku",
                        "severity": "WARN" if record_check["is_valid"] else "ERROR",
                        "sku_code": sku_code,
                        "message": f"Audit flagged {sku_code}: {'; '.join(record_check['issues'] + record_check['warnings'])}",
                        "details": {"quality_score": series_check["quality_score"]},
                    }
                )
            elif series_check["stockout_days"] > 0 or series_check["anomaly_count"] > 2:
                logs.append(
                    {
                        "agent_name": "DataAuditorAgent",
                        "step": "clean_demand",
                        "severity": "INFO",
                        "sku_code": sku_code,
                        "message": (
                            f"Imputed {series_check['stockout_days']} censored stockout days & flagged "
                            f"{series_check['anomaly_count']} demand spikes for {sku_code}."
                        ),
                        "details": {"quality_score": series_check["quality_score"]},
                    }
                )

        logs.append(
            {
                "agent_name": "DataAuditorAgent",
                "step": "audit_complete",
                "severity": "INFO",
                "sku_code": None,
                "message": f"Completed data quality audit across {len(state['sku_inputs'])} SKUs ({anomalies} signals detected).",
                "details": {"anomalies_detected": anomalies},
            }
        )

        return {
            "validation_results": validation_results,
            "anomalies_detected": anomalies,
            "logs": logs,
        }

    def _node_demand_forecaster(self, state: SupplyChainAgentState) -> Dict[str, Any]:
        forecast_results: Dict[str, Dict[str, Any]] = {}
        logs: List[AgentStepLog] = list(state.get("logs", []))

        rising_skus: List[str] = []
        for item in state["sku_inputs"]:
            sku_code = item["sku_code"]
            cleaned_series = state["validation_results"][sku_code]["series_check"]["cleaned_series"]
            fc = DemandForecaster.forecast_demand(
                dates=item.get("dates", []),
                demand_series=cleaned_series or item.get("units_sold", []),
                horizon_days=30,
            )
            forecast_results[sku_code] = fc
            if fc["trend_direction"] == "RISING":
                rising_skus.append(sku_code)

        logs.append(
            {
                "agent_name": "DemandForecasterAgent",
                "step": "forecast_30d",
                "severity": "INFO",
                "sku_code": None,
                "message": (
                    f"Generated 30-day Holt-Winters seasonal forecasts for {len(forecast_results)} SKUs. "
                    f"Rising demand trends detected on: {', '.join(rising_skus[:6]) or 'None'}."
                ),
                "details": {"rising_skus": rising_skus},
            }
        )

        return {"forecast_results": forecast_results, "logs": logs}

    def _node_inventory_optimizer(self, state: SupplyChainAgentState) -> Dict[str, Any]:
        optimization_results: Dict[str, Dict[str, Any]] = {}
        logs: List[AgentStepLog] = list(state.get("logs", []))
        critical_count = 0
        low_count = 0

        for item in state["sku_inputs"]:
            sku_code = item["sku_code"]
            fc = state["forecast_results"][sku_code]
            target_sl = state.get("service_level_override") or item["service_level_target"]

            metrics = InventoryMathEngine.compute_policy_metrics(
                current_stock=item["current_stock"],
                in_transit_stock=item["in_transit_stock"],
                reserved_stock=item["reserved_stock"],
                avg_daily_demand=fc["avg_daily_forecast"],
                demand_std_dev=fc["demand_std_dev"],
                lead_time_days=item["lead_time_days"],
                lead_time_std_days=item["lead_time_std_days"],
                unit_cost=item["unit_cost"],
                holding_cost_rate=item["holding_cost_rate"],
                ordering_cost=item["ordering_cost"],
                service_level_target=target_sl,
                moq=item["moq"],
                shelf_life_days=item.get("shelf_life_days"),
            )
            optimization_results[sku_code] = metrics

            if metrics["stock_status"] == "CRITICAL":
                critical_count += 1
                logs.append(
                    {
                        "agent_name": "InventoryOptimizerAgent",
                        "step": "policy_alert",
                        "severity": "WARN",
                        "sku_code": sku_code,
                        "message": (
                            f"CRITICAL stock posture on {sku_code}: {metrics['days_of_supply']} days of supply "
                            f"(Position {metrics['inventory_position']} <= ROP {metrics['reorder_point']})."
                        ),
                        "details": metrics,
                    }
                )
            elif metrics["stock_status"] == "LOW":
                low_count += 1

        logs.append(
            {
                "agent_name": "InventoryOptimizerAgent",
                "step": "optimization_complete",
                "severity": "INFO",
                "sku_code": None,
                "message": (
                    f"Recalculated Safety Stock, ROP & EOQ for {len(optimization_results)} SKUs "
                    f"({critical_count} Critical, {low_count} Low)."
                ),
                "details": {"critical_count": critical_count, "low_count": low_count},
            }
        )

        return {"optimization_results": optimization_results, "logs": logs}

    def _node_procurement_strategist(self, state: SupplyChainAgentState) -> Dict[str, Any]:
        proposed_orders: List[ProposedOrderItem] = []
        logs: List[AgentStepLog] = list(state.get("logs", []))
        auto_approve = state.get("auto_approve_low_risk", False)

        for item in state["sku_inputs"]:
            sku_code = item["sku_code"]
            opt = state["optimization_results"][sku_code]
            fc = state["forecast_results"][sku_code]

            qty = opt["recommended_order_qty"]
            if qty <= 0:
                continue

            total_cost = round(qty * item["unit_cost"], 2)
            risk_flags: List[str] = []
            if opt["stock_status"] == "CRITICAL":
                risk_flags.append("IMMEDIATE_STOCKOUT_RISK")
            if item["supplier_reliability"] < 0.90:
                risk_flags.append("LOW_SUPPLIER_RELIABILITY")
            if total_cost >= self.settings.HIGH_VALUE_APPROVAL_THRESHOLD:
                risk_flags.append("HIGH_VALUE_PO")
            if fc["trend_direction"] == "RISING":
                risk_flags.append("DEMAND_SURGE_TREND")
            if item.get("shelf_life_days"):
                risk_flags.append("PERISHABLE_CAP_APPLIED")

            urgency = "CRITICAL" if opt["stock_status"] == "CRITICAL" else "HIGH" if opt["days_of_supply"] < item["lead_time_days"] * 1.4 else "MEDIUM"

            memories = self.memory.search(
                f"{sku_code} {item['supplier_name']} {item['category']}", top_k=2, sku_code=sku_code
            )
            memory_context = " | ".join(m["text"] for m in memories) if memories else "No prior exception notes."

            llm_rationale = _call_llm_text(
                "You write concise procurement justifications grounded strictly in provided numbers.",
                PROCUREMENT_RATIONALE_PROMPT.format(
                    sku_code=sku_code,
                    sku_name=item["name"],
                    recommended_qty=qty,
                    total_cost=total_cost,
                    supplier_name=item["supplier_name"],
                    current_stock=item["current_stock"],
                    in_transit_stock=item["in_transit_stock"],
                    reorder_point=opt["reorder_point"],
                    safety_stock=opt["safety_stock"],
                    avg_daily_demand=fc["avg_daily_forecast"],
                    trend_direction=fc["trend_direction"],
                    mape=fc["mape"],
                    days_of_supply=opt["days_of_supply"],
                    lead_time_days=item["lead_time_days"],
                    reliability_pct=round(item["supplier_reliability"] * 100, 1),
                    risk_flags=", ".join(risk_flags) or "None",
                    memory_context=memory_context,
                ),
            )

            rationale = llm_rationale or (
                f"Inventory position ({opt['inventory_position']} units; {opt['days_of_supply']} days of supply) "
                f"breached the reorder point of {opt['reorder_point']} units against a {fc['avg_daily_forecast']}/day "
                f"{fc['trend_direction'].lower()} demand forecast (MAPE {fc['mape']}%). "
                f"Ordering {qty} units (${total_cost:,.2f}) from {item['supplier_name']} restores buffer above "
                f"safety stock ({opt['safety_stock']} units) across a {item['lead_time_days']}-day lead time."
            )

            quality_score = state["validation_results"][sku_code]["series_check"]["quality_score"]
            confidence = round(min(0.98, max(0.70, 0.55 + 0.30 * quality_score + 0.12 * item["supplier_reliability"])), 2)

            can_auto_approve = (
                auto_approve
                and total_cost < self.settings.HIGH_VALUE_APPROVAL_THRESHOLD
                and "LOW_SUPPLIER_RELIABILITY" not in risk_flags
                and urgency != "CRITICAL"
            )

            proposed_orders.append(
                {
                    "sku_id": item["sku_id"],
                    "sku_code": sku_code,
                    "sku_name": item["name"],
                    "supplier_id": item["supplier_id"],
                    "supplier_name": item["supplier_name"],
                    "recommended_qty": qty,
                    "unit_cost": item["unit_cost"],
                    "total_cost": total_cost,
                    "urgency": urgency,
                    "confidence_score": confidence,
                    "expected_delivery_days": item["lead_time_days"],
                    "ai_rationale": rationale,
                    "risk_flags": risk_flags,
                    "auto_approved": can_auto_approve,
                }
            )

        total_spend = sum(o["total_cost"] for o in proposed_orders)
        auto_count = sum(1 for o in proposed_orders if o["auto_approved"])
        summary = (
            f"Analyzed {len(state['sku_inputs'])} SKUs, detected {state['anomalies_detected']} data/demand signals, "
            f"and staged {len(proposed_orders)} replenishment POs totaling ${total_spend:,.2f} "
            f"({auto_count} auto-approved, {len(proposed_orders) - auto_count} queued for HITL review)."
        )

        logs.append(
            {
                "agent_name": "ProcurementStrategistAgent",
                "step": "stage_purchase_orders",
                "severity": "INFO",
                "sku_code": None,
                "message": summary,
                "details": {"orders_count": len(proposed_orders), "total_spend": round(total_spend, 2)},
            }
        )

        return {
            "proposed_orders": proposed_orders,
            "logs": logs,
            "executive_summary": summary,
        }

    def run_pipeline(
        self,
        db: Session,
        sku_codes: Optional[List[str]] = None,
        service_level_override: Optional[float] = None,
        auto_approve_low_risk: bool = False,
        trigger_source: str = "manual_dashboard",
    ) -> Dict[str, Any]:
        """Load SKUs + sales history from SQLite, run LangGraph workflow, and persist results."""
        run_id = f"run_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"

        query = db.query(SKU)
        if sku_codes:
            query = query.filter(SKU.sku_code.in_(sku_codes))
        skus = query.order_by(SKU.sku_code).all()

        sku_inputs: List[Dict[str, Any]] = []
        sku_map: Dict[str, SKU] = {}

        for sku in skus:
            sku_map[sku.sku_code] = sku
            records = (
                db.query(SalesRecord)
                .filter(SalesRecord.sku_id == sku.id)
                .order_by(SalesRecord.date.asc())
                .all()
            )
            supplier = sku.supplier
            sku_inputs.append(
                {
                    "sku_id": sku.id,
                    "sku_code": sku.sku_code,
                    "name": sku.name,
                    "category": sku.category,
                    "current_stock": sku.current_stock,
                    "in_transit_stock": sku.in_transit_stock,
                    "reserved_stock": sku.reserved_stock,
                    "unit_cost": sku.unit_cost,
                    "selling_price": sku.selling_price,
                    "holding_cost_rate": sku.holding_cost_rate,
                    "ordering_cost": sku.ordering_cost,
                    "lead_time_days": sku.lead_time_days,
                    "lead_time_std_days": supplier.lead_time_std_days if supplier else 1.5,
                    "service_level_target": sku.service_level_target,
                    "moq": sku.moq,
                    "shelf_life_days": sku.shelf_life_days,
                    "supplier_id": sku.supplier_id,
                    "supplier_name": supplier.name if supplier else "Default Supplier",
                    "supplier_reliability": supplier.reliability_score if supplier else 0.92,
                    "dates": [r.date for r in records],
                    "units_sold": [r.units_sold for r in records],
                    "stockout_flags": [r.stockout_flag for r in records],
                }
            )

        initial_state: SupplyChainAgentState = {
            "run_id": run_id,
            "trigger_source": trigger_source,
            "service_level_override": service_level_override,
            "auto_approve_low_risk": auto_approve_low_risk,
            "sku_inputs": sku_inputs,
            "validation_results": {},
            "forecast_results": {},
            "optimization_results": {},
            "proposed_orders": [],
            "logs": [],
            "anomalies_detected": 0,
            "executive_summary": "",
        }

        final_state = self.graph.invoke(initial_state)

        # Update SKU metrics in DB
        for sku_code, opt in final_state["optimization_results"].items():
            sku_obj = sku_map.get(sku_code)
            fc = final_state["forecast_results"].get(sku_code, {})
            if sku_obj:
                sku_obj.safety_stock = opt["safety_stock"]
                sku_obj.reorder_point = opt["reorder_point"]
                sku_obj.eoq = opt["eoq"]
                sku_obj.avg_daily_demand = fc.get("avg_daily_forecast", sku_obj.avg_daily_demand)
                sku_obj.demand_std_dev = fc.get("demand_std_dev", sku_obj.demand_std_dev)
                sku_obj.days_of_supply = opt["days_of_supply"]
                sku_obj.stock_status = opt["stock_status"]

        # Persist proposed POs (avoid duplicating open PENDING_APPROVAL POs for same SKU)
        created_orders: List[PurchaseOrder] = []
        existing_pending_sku_ids = {
            po.sku_id
            for po in db.query(PurchaseOrder)
            .filter(PurchaseOrder.status == "PENDING_APPROVAL")
            .all()
        }

        po_counter = db.query(PurchaseOrder).count() + 1
        for item in final_state["proposed_orders"]:
            if item["sku_id"] in existing_pending_sku_ids and not item["auto_approved"]:
                continue

            status = "APPROVED" if item["auto_approved"] else "PENDING_APPROVAL"
            po = PurchaseOrder(
                po_number=f"PO-{datetime.now(timezone.utc).strftime('%Y%m')}-{po_counter:04d}",
                sku_id=item["sku_id"],
                supplier_id=item["supplier_id"],
                recommended_qty=item["recommended_qty"],
                approved_qty=item["recommended_qty"] if item["auto_approved"] else None,
                unit_cost=item["unit_cost"],
                total_cost=item["total_cost"],
                status=status,
                urgency=item["urgency"],
                confidence_score=item["confidence_score"],
                expected_delivery_days=item["expected_delivery_days"],
                ai_rationale=item["ai_rationale"],
                risk_flags=json.dumps(item["risk_flags"]),
                reviewed_by="Autonomous Policy Guardrail" if item["auto_approved"] else None,
                reviewed_at=datetime.now(timezone.utc) if item["auto_approved"] else None,
            )
            po_counter += 1
            db.add(po)
            created_orders.append(po)

            if item["auto_approved"]:
                sku_obj = sku_map.get(item["sku_code"])
                if sku_obj:
                    sku_obj.in_transit_stock += item["recommended_qty"]

        # Persist agent execution logs
        created_logs: List[AgentLog] = []
        for entry in final_state["logs"]:
            log_row = AgentLog(
                run_id=run_id,
                agent_name=entry["agent_name"],
                step=entry["step"],
                severity=entry["severity"],
                sku_code=entry.get("sku_code"),
                message=entry["message"],
                details_json=json.dumps(entry.get("details", {})),
            )
            db.add(log_row)
            created_logs.append(log_row)

        self.memory.add_memory(
            text=f"Agent Run {run_id}: {final_state['executive_summary']}",
            category="agent_run",
            metadata={"run_id": run_id, "orders": len(created_orders)},
        )

        db.commit()
        for po in created_orders:
            db.refresh(po)
        for log_row in created_logs:
            db.refresh(log_row)

        return {
            "run_id": run_id,
            "status": "COMPLETED",
            "skus_analyzed": len(sku_inputs),
            "anomalies_detected": final_state["anomalies_detected"],
            "orders_generated": len(created_orders),
            "auto_approved_orders": sum(1 for o in created_orders if o.status == "APPROVED"),
            "total_recommended_spend": round(sum(o.total_cost for o in created_orders), 2),
            "summary": final_state["executive_summary"],
            "logs": created_logs,
            "generated_orders": created_orders,
        }


class SupplyChainCopilot:
    """Grounded conversational AI copilot with live SQL + semantic vector memory retrieval."""

    def __init__(self) -> None:
        self.memory = SupplyChainVectorMemory()
        self.memory.seed_defaults_if_empty()

    def answer(self, db: Session, message: str, session_id: str = "default", include_memory: bool = True) -> Dict[str, Any]:
        skus = db.query(SKU).all()
        suppliers = db.query(Supplier).all()
        pending_pos = db.query(PurchaseOrder).filter(PurchaseOrder.status == "PENDING_APPROVAL").all()

        critical_skus = [s for s in skus if s.stock_status == "CRITICAL"]
        low_skus = [s for s in skus if s.stock_status == "LOW"]
        overstock_skus = [s for s in skus if s.stock_status == "OVERSTOCK"]
        total_value = sum(s.current_stock * s.unit_cost for s in skus)

        msg_lower = message.lower()
        referenced_skus = [
            s.sku_code for s in skus if s.sku_code.lower() in msg_lower or s.name.lower() in msg_lower
        ]

        memory_hits = self.memory.search(message, top_k=3) if include_memory else []

        # Build compact grounded snapshot for LLM or deterministic response
        sku_highlights = []
        focus_list = [s for s in skus if s.sku_code in referenced_skus] or sorted(
            skus, key=lambda x: x.days_of_supply
        )[:6]
        for s in focus_list:
            sku_highlights.append(
                f"{s.sku_code} ({s.name}): stock={s.current_stock}, in_transit={s.in_transit_stock}, "
                f"ROP={s.reorder_point}, SS={s.safety_stock}, DoS={s.days_of_supply}d, status={s.stock_status}, "
                f"demand={s.avg_daily_demand}/d, supplier={s.supplier.name if s.supplier else 'N/A'}"
            )

        context_block = (
            f"Portfolio Summary: {len(skus)} SKUs (${total_value:,.2f} inventory value), "
            f"{len(critical_skus)} CRITICAL, {len(low_skus)} LOW, {len(overstock_skus)} OVERSTOCK. "
            f"Pending HITL POs: {len(pending_pos)} (${sum(p.total_cost for p in pending_pos):,.2f}). "
            f"Suppliers: {len(suppliers)}.\n"
            f"Focus SKUs:\n- " + "\n- ".join(sku_highlights) + "\n"
            f"Memory Hits:\n- " + ("\n- ".join(m["text"] for m in memory_hits) if memory_hits else "None")
        )

        llm_reply = _call_llm_text(
            COPILOT_SYSTEM_PROMPT,
            f"Context:\n{context_block}\n\nUser Question: {message}",
        )

        if llm_reply:
            mode = "llm"
            reply = llm_reply
        else:
            mode = "grounded_deterministic"
            reply = self._build_deterministic_reply(
                message=message,
                skus=skus,
                critical_skus=critical_skus,
                low_skus=low_skus,
                overstock_skus=overstock_skus,
                pending_pos=pending_pos,
                suppliers=suppliers,
                focus_list=focus_list,
                total_value=total_value,
                memory_hits=memory_hits,
            )

        suggested_actions = []
        if critical_skus:
            suggested_actions.append(f"Review {len(critical_skus)} critical SKUs in HITL Queue")
        if pending_pos:
            suggested_actions.append(f"Approve or modify {len(pending_pos)} pending purchase orders")
        suggested_actions.append("Run a +35% demand stress test in What-If Simulator")

        return {
            "reply": reply,
            "session_id": session_id,
            "referenced_skus": referenced_skus or [s.sku_code for s in focus_list[:3]],
            "memory_hits": memory_hits,
            "suggested_actions": suggested_actions,
            "mode": mode,
        }

    @staticmethod
    def _build_deterministic_reply(
        message: str,
        skus: List[SKU],
        critical_skus: List[SKU],
        low_skus: List[SKU],
        overstock_skus: List[SKU],
        pending_pos: List[PurchaseOrder],
        suppliers: List[Supplier],
        focus_list: List[SKU],
        total_value: float,
        memory_hits: List[Dict[str, Any]],
    ) -> str:
        q = message.lower()
        lines: List[str] = []

        if any(k in q for k in ["critical", "stockout", "urgent", "risk", "low"]):
            lines.append(
                f"### Live Stockout & Risk Briefing\n"
                f"Across **{len(skus)} active SKUs** (${total_value:,.2f} on-hand value), there are "
                f"**{len(critical_skus)} CRITICAL** and **{len(low_skus)} LOW** stock items:"
            )
            for s in (critical_skus + low_skus)[:6]:
                lines.append(
                    f"- **{s.sku_code} ({s.name})**: `{s.current_stock}` on-hand (`{s.days_of_supply}d` supply) "
                    f"vs. Reorder Point `{s.reorder_point}` and Safety Stock `{s.safety_stock}` — Status: **{s.stock_status}**."
                )
        elif any(k in q for k in ["po", "order", "approval", "hitl", "queue", "spend"]):
            total_po = sum(p.total_cost for p in pending_pos)
            lines.append(
                f"### HITL Procurement Queue Summary\n"
                f"There are **{len(pending_pos)} pending purchase orders** totaling **${total_po:,.2f}** awaiting manager decision:"
            )
            for p in pending_pos[:5]:
                lines.append(
                    f"- **{p.po_number}** ({p.sku.sku_code if p.sku else ''}): `{p.recommended_qty}` units "
                    f"(${p.total_cost:,.2f}) | Urgency: **{p.urgency}** | Confidence: `{int(p.confidence_score * 100)}%`"
                )
        elif any(k in q for k in ["supplier", "vendor", "lead time", "reliability"]):
            lines.append("### Supplier Lead-Time & Reliability Assessment")
            for sup in sorted(suppliers, key=lambda x: x.reliability_score):
                lines.append(
                    f"- **{sup.name}** (`{sup.code}`, {sup.region}): Avg Lead Time `{sup.avg_lead_time_days}d` "
                    f"(±{sup.lead_time_std_days}d), Reliability `{sup.reliability_score * 100:.1f}%`, "
                    f"On-Time `{sup.on_time_rate * 100:.1f}%`."
                )
        elif any(k in q for k in ["overstock", "excess", "capital", "working capital"]):
            excess_val = sum(max(0, s.current_stock - s.reorder_point) * s.unit_cost for s in overstock_skus)
            lines.append(
                f"### Working Capital & Overstock Optimization\n"
                f"**{len(overstock_skus)} SKUs** are currently overstocked, tying up roughly **${excess_val:,.2f}** in excess buffer:"
            )
            for s in overstock_skus[:5]:
                lines.append(
                    f"- **{s.sku_code} ({s.name})**: `{s.current_stock}` units (`{s.days_of_supply}d` supply vs. EOQ `{s.eoq}`)."
                )
        else:
            lines.append(
                f"### Supply Chain Executive Snapshot\n"
                f"- **Catalog Health**: {len(skus)} SKUs (${total_value:,.2f} on-hand) — "
                f"{len(critical_skus)} Critical, {len(low_skus)} Low, {len(overstock_skus)} Overstock.\n"
                f"- **Procurement Queue**: {len(pending_pos)} POs pending HITL review (${sum(p.total_cost for p in pending_pos):,.2f})."
            )
            for s in focus_list[:4]:
                lines.append(
                    f"- **{s.sku_code} ({s.name})**: `{s.current_stock}` units (`{s.days_of_supply}d` supply), "
                    f"ROP `{s.reorder_point}`, EOQ `{s.eoq}` ({s.stock_status})."
                )

        if memory_hits:
            lines.append("\n**Relevant Institutional Memory:**")
            for mem in memory_hits[:2]:
                lines.append(f"- _{mem['text']}_")

        return "\n".join(lines)
