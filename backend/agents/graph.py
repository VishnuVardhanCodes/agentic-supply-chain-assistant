"""LangGraph 4-agent replenishment orchestration with Groq LLM + deterministic fallback."""

import json
import math
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

import config
from agents.prompts import COPILOT_SYSTEM_PROMPT, OPTIMIZE_ROA_PROMPT
from agents.state import SupplyChainState
from database import AgentLog, PurchaseOrder, SKU, SalesHistory, Supplier
from tools.forecaster import forecast_sku_demand
from tools.inventory_math import (
    allocate_marlim_warehouse_capacity,
    calculate_eoq,
    calculate_marlim_weighted_cost,
    calculate_reorder_point,
    calculate_safety_stock,
)
from tools.vector_memory import InventoryVectorMemory


def _invoke_groq_json(prompt: str) -> Optional[Dict[str, Any]]:
    """Call ChatGroq llama-3.3-70b-versatile with strict JSON extraction; return None on failure."""
    if not config.has_valid_groq_key():
        return None
    try:
        from langchain_groq import ChatGroq

        llm = ChatGroq(
            model=config.GROQ_MODEL,
            temperature=0.1,
            api_key=config.GROQ_API_KEY,
            timeout=15,
        )
        response = llm.invoke(prompt)
        raw_text = str(response.content).strip()
        match = re.search(r"\{.*\}", raw_text, re.DOTALL)
        if not match:
            return None
        parsed = json.loads(match.group(0))
        if isinstance(parsed, dict) and "order_quantity" in parsed:
            return parsed
        return None
    except Exception:
        return None


def invoke_groq_chat(system_prompt: str, user_prompt: str) -> Optional[str]:
    """Call ChatGroq for conversational Copilot; return None gracefully if unavailable."""
    if not config.has_valid_groq_key():
        return None
    try:
        from langchain_core.messages import HumanMessage, SystemMessage
        from langchain_groq import ChatGroq

        llm = ChatGroq(
            model=config.GROQ_MODEL,
            temperature=0.1,
            api_key=config.GROQ_API_KEY,
            timeout=15,
        )
        resp = llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        content = str(resp.content).strip()
        return content or None
    except Exception:
        return None


class SupplyChainWorkflow:
    """Four-node LangGraph workflow: monitor_ima -> forecast_dfa -> optimize_roa -> procure_spa."""

    def __init__(self) -> None:
        self.memory = InventoryVectorMemory()
        self.graph = self._compile_graph()

    def _compile_graph(self):
        builder = StateGraph(SupplyChainState)
        builder.add_node("monitor_ima", self._node_monitor_ima)
        builder.add_node("forecast_dfa", self._node_forecast_dfa)
        builder.add_node("optimize_roa", self._node_optimize_roa)
        builder.add_node("procure_spa", self._node_procure_spa)

        builder.add_edge(START, "monitor_ima")
        builder.add_edge("monitor_ima", "forecast_dfa")
        builder.add_edge("forecast_dfa", "optimize_roa")
        builder.add_edge("optimize_roa", "procure_spa")
        builder.add_edge("procure_spa", END)
        return builder.compile()

    def _node_monitor_ima(self, state: SupplyChainState) -> Dict[str, Any]:
        logs = list(state.get("agent_logs", []))
        disruption = state.get("disruption_context") or {}
        cat_filter = disruption.get("category")

        flagged: List[Dict[str, Any]] = []
        updated_skus: List[Dict[str, Any]] = []

        for sku in state["all_skus"]:
            if cat_filter and cat_filter != "ALL" and sku["category"] != cat_filter:
                updated_skus.append(sku)
                continue

            ip = sku["on_hand_stock"] + sku["incoming_stock"] - sku["backlog"]
            rop = sku["rop"]
            ss = sku["safety_stock"]

            if sku["on_hand_stock"] <= ss or ip <= ss * 1.1:
                sku["status"] = "CRITICAL"
            elif ip <= rop:
                sku["status"] = "LOW_STOCK"
            else:
                sku["status"] = "HEALTHY"

            updated_skus.append(sku)
            if ip <= rop or sku["status"] in ("CRITICAL", "LOW_STOCK"):
                flagged.append({**sku, "inventory_position": ip})

        logs.append(
            {
                "agent_name": "InventoryMonitoringAgent (IMA)",
                "sku_id": None,
                "message": (
                    f"Scanned {len(updated_skus)} SKUs; flagged {len(flagged)} SKUs where Inventory Position <= ROP."
                ),
            }
        )
        return {"all_skus": updated_skus, "flagged_skus": flagged, "agent_logs": logs}

    def _node_forecast_dfa(self, state: SupplyChainState) -> Dict[str, Any]:
        logs = list(state.get("agent_logs", []))
        disruption = state.get("disruption_context") or {}
        surge_pct = float(disruption.get("demand_surge_pct", 0.0))
        surge_mult = max(0.3, 1.0 + surge_pct / 100.0)

        forecast_updates: Dict[str, Dict[str, Any]] = {}
        updated_flagged: List[Dict[str, Any]] = []

        for sku in state["flagged_skus"]:
            fc = forecast_sku_demand(sku.get("recent_sales", []), horizon=7)
            adj_mu_d = round(fc["mu_d"] * surge_mult, 2)
            adj_sigma_d = round(fc["sigma_d"] * math.sqrt(surge_mult), 2)
            ss = calculate_safety_stock(adj_sigma_d, sku["lead_time"], z=config.DEFAULT_Z)
            rop = calculate_reorder_point(adj_mu_d, sku["lead_time"], ss)
            eoq = calculate_eoq(adj_mu_d * 365.0, ordering_cost=55.0, holding_cost=sku["holding_cost"])

            sku_updated = {
                **sku,
                "mu_d": adj_mu_d,
                "sigma_d": adj_sigma_d,
                "safety_stock": ss,
                "rop": rop,
                "eoq": eoq,
                "lead_time_demand": round(adj_mu_d * sku["lead_time"], 2),
                "surge_mult": surge_mult,
            }
            updated_flagged.append(sku_updated)
            forecast_updates[sku["sku_id"]] = sku_updated

        logs.append(
            {
                "agent_name": "DemandForecastingAgent (DFA)",
                "sku_id": None,
                "message": (
                    f"Confirmed lead-time demand & Exponential Smoothing parameters for {len(updated_flagged)} flagged SKUs "
                    f"(surge multiplier: {surge_mult:.2f}x)."
                ),
            }
        )
        return {
            "flagged_skus": updated_flagged,
            "forecast_updates": forecast_updates,
            "agent_logs": logs,
        }

    def _node_optimize_roa(self, state: SupplyChainState) -> Dict[str, Any]:
        logs = list(state.get("agent_logs", []))
        proposed: List[Dict[str, Any]] = []

        total_current_stock = sum(int(s["on_hand_stock"]) for s in state["all_skus"])
        total_incoming = sum(int(s["incoming_stock"]) for s in state["all_skus"])

        for sku in state["flagged_skus"]:
            ip = sku["on_hand_stock"] + sku["incoming_stock"] - sku["backlog"]
            state_vec = [
                float(sku["on_hand_stock"]),
                float(sku["backlog"]),
                0.0,
                float(sku["lead_time"]),
                float(sku["incoming_stock"]),
            ]
            episodes = self.memory.retrieve_similar(state_vec, k=6, tau=50.0)
            episodes_text = "\n".join(
                f"- {ep['episode_id']} (dist={ep['distance']}): ordered {ep['action']}u, reward={ep['reward']}"
                for ep in episodes
            )

            prompt = OPTIMIZE_ROA_PROMPT.format(
                sku_id=sku["sku_id"],
                name=sku["name"],
                category=sku["category"],
                on_hand=sku["on_hand_stock"],
                incoming=sku["incoming_stock"],
                backlog=sku["backlog"],
                lead_time=sku["lead_time"],
                mu_d=sku["mu_d"],
                sigma_d=sku["sigma_d"],
                safety_stock=sku["safety_stock"],
                rop=sku["rop"],
                eoq=sku["eoq"],
                surge_mult=round(sku.get("surge_mult", 1.0), 2),
                episodes_text=episodes_text,
            )

            llm_out = _invoke_groq_json(prompt)
            deficit = max(0, sku["rop"] + sku["safety_stock"] - ip)
            fallback_qty = max(sku["eoq"], deficit)

            if llm_out is not None:
                try:
                    qty = max(0, int(llm_out["order_quantity"]))
                    rationale = str(llm_out.get("rationale", "")).strip() or (
                        f"Groq ROA recommended {qty}u based on IP={ip}, ROP={sku['rop']}, and top-6 memory episodes."
                    )
                except (ValueError, TypeError):
                    qty = fallback_qty
                    rationale = (
                        f"Fallback deterministic policy: IP ({ip}) <= ROP ({sku['rop']}); ordering {qty}u "
                        f"to cover {sku['lead_time']}d lead-time demand + {sku['safety_stock']}u safety stock."
                    )
            else:
                qty = fallback_qty
                avg_ep_action = (
                    round(sum(ep["action"] for ep in episodes) / len(episodes)) if episodes else qty
                )
                rationale = (
                    f"IP ({ip}u) breached ROP ({sku['rop']}u) at {sku['mu_d']}/day forecast; "
                    f"ordering {qty}u aligns with EOQ ({sku['eoq']}u) and top-6 similar ChromaDB episodes (avg {avg_ep_action}u)."
                )

            if qty <= 0:
                continue

            marlim_cost = calculate_marlim_weighted_cost(
                order_qty=qty,
                on_hand_after=max(0.0, sku["on_hand_stock"] - sku["mu_d"]),
                backlog_next=sku["backlog"],
                ordering_cost=55.0,
                holding_cost=sku["holding_cost"],
                shortage_cost=sku["shortage_cost"],
            )

            proposed.append(
                {
                    "sku_id": sku["sku_id"],
                    "name": sku["name"],
                    "category": sku["category"],
                    "quantity": qty,
                    "shortage_cost": sku["shortage_cost"],
                    "unit_cost": sku["unit_cost"],
                    "cot_rationale": rationale,
                    "marlim_cost": marlim_cost,
                    "state_vec": state_vec,
                }
            )

        # Enforce MARLIM shared warehouse capacity (Lambda_k)
        proposed = allocate_marlim_warehouse_capacity(
            current_total_stock=total_current_stock,
            current_total_incoming=total_incoming,
            proposed_orders=proposed,
            max_capacity=config.MAX_WAREHOUSE_CAPACITY,
        )
        capped_count = sum(1 for p in proposed if p.get("capacity_capped"))
        proposed = [p for p in proposed if p["quantity"] > 0]

        for p in proposed:
            self.memory.add_episode(
                episode_id=f"live_{p['sku_id']}_{uuid.uuid4().hex[:6]}",
                state_vec=p["state_vec"],
                action=p["quantity"],
                reward=-p["marlim_cost"],
                rationale=p["cot_rationale"],
                sku_id=p["sku_id"],
            )
            logs.append(
                {
                    "agent_name": "ReorderOptimizationAgent (ROA)",
                    "sku_id": p["sku_id"],
                    "message": (
                        f"Proposed {p['quantity']}u for {p['sku_id']} "
                        f"{'[MARLIM capacity-capped]' if p.get('capacity_capped') else ''}: {p['cot_rationale']}"
                    ),
                }
            )

        return {
            "proposed_orders": proposed,
            "capacity_capped_count": capped_count,
            "agent_logs": logs,
        }

    def _node_procure_spa(self, state: SupplyChainState) -> Dict[str, Any]:
        logs = list(state.get("agent_logs", []))
        disruption = state.get("disruption_context") or {}
        delayed_supplier_id = disruption.get("supplier_id")
        delay_days = int(disruption.get("delay_days", 0))
        suppliers_by_cat: Dict[str, List[Dict[str, Any]]] = disruption.get("suppliers_by_cat", {})

        created_pos: List[Dict[str, Any]] = []
        today = datetime.now(timezone.utc).date()

        for item in state["proposed_orders"]:
            cat_suppliers = list(suppliers_by_cat.get(item["category"], []))
            if not cat_suppliers:
                continue

            # Apply simulated disruption delay & rank suppliers on landed cost + lead time + SLA reliability
            scored_vendors: List[tuple[float, Dict[str, Any], bool]] = []
            for sup in cat_suppliers:
                is_delayed = bool(delayed_supplier_id and sup["supplier_id"] == delayed_supplier_id)
                eff_lt = sup["lead_time"] + (delay_days if is_delayed else 0)
                score = (sup["unit_price"] * 0.50) + (eff_lt * 3.0) - (sup["reliability_score"] * 50.0)
                scored_vendors.append((score, {**sup, "effective_lead_time": eff_lt}, is_delayed))

            scored_vendors.sort(key=lambda tup: tup[0])
            winner_score, winner, winner_delayed = scored_vendors[0]
            runner_up = scored_vendors[1][1]["name"] if len(scored_vendors) > 1 else "N/A"
            rerouted = bool(delayed_supplier_id and any(s[2] for s in scored_vendors) and not winner_delayed)

            qty = max(int(winner["moq"]), int(item["quantity"]))
            unit_price = float(winner["unit_price"])
            total_cost = round(qty * unit_price, 2)
            expected_delivery = (today + timedelta(days=int(winner["effective_lead_time"]))).isoformat()

            # HITL Governance Gate: Auto-approve <= $1000 unless rerouted due to disruption
            if total_cost <= config.HITL_THRESHOLD and not rerouted:
                status = "AUTO_APPROVED"
            else:
                status = "PENDING_APPROVAL"

            extra_note = (
                f" Rerouted away from disrupted vendor {delayed_supplier_id} (+{delay_days}d delay)."
                if rerouted
                else ""
            )
            rationale = f"{item['cot_rationale']} Selected {winner['name']} (vs {runner_up}).{extra_note}".strip()

            po_id = f"PO-{today.strftime('%Y%m%d')}-{uuid.uuid4().hex[:5].upper()}"
            created_pos.append(
                {
                    "po_id": po_id,
                    "sku_id": item["sku_id"],
                    "sku_name": item["name"],
                    "supplier_id": winner["supplier_id"],
                    "supplier_name": winner["name"],
                    "runner_up_supplier": runner_up,
                    "quantity": qty,
                    "unit_cost": unit_price,
                    "total_cost": total_cost,
                    "expected_delivery": expected_delivery,
                    "status": status,
                    "cot_rationale": rationale,
                }
            )

            logs.append(
                {
                    "agent_name": "SupplierProcurementAgent (SPA)",
                    "sku_id": item["sku_id"],
                    "message": (
                        f"Drafted {po_id} ({qty}u @ ${unit_price:.2f} = ${total_cost:,.2f}) via {winner['name']} -> {status}."
                    ),
                }
            )

        auto_cnt = sum(1 for po in created_pos if po["status"] == "AUTO_APPROVED")
        pending_cnt = sum(1 for po in created_pos if po["status"] == "PENDING_APPROVAL")
        summary = (
            f"Multi-agent cycle analyzed {len(state['all_skus'])} SKUs, flagged {len(state['flagged_skus'])}, "
            f"staged {len(created_pos)} Purchase Orders ({auto_cnt} AUTO_APPROVED, {pending_cnt} PENDING_APPROVAL)."
        )
        return {"created_pos": created_pos, "agent_logs": logs, "summary": summary}

    def execute_cycle(
        self,
        db: Session,
        disruption_context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Run the full LangGraph pipeline against live SQLite data and persist POs + logs."""
        skus = db.query(SKU).order_by(SKU.sku_id).all()
        suppliers = db.query(Supplier).all()

        suppliers_by_cat: Dict[str, List[Dict[str, Any]]] = {}
        for sup in suppliers:
            suppliers_by_cat.setdefault(sup.category, []).append(
                {
                    "supplier_id": sup.supplier_id,
                    "name": sup.name,
                    "category": sup.category,
                    "unit_price": sup.unit_price,
                    "lead_time": sup.lead_time,
                    "moq": sup.moq,
                    "reliability_score": sup.reliability_score,
                }
            )

        sku_dicts: List[Dict[str, Any]] = []
        sku_map: Dict[str, SKU] = {}
        for s in skus:
            sku_map[s.sku_id] = s
            recent = (
                db.query(SalesHistory.quantity_sold)
                .filter(SalesHistory.sku_id == s.sku_id)
                .order_by(SalesHistory.sale_date.desc())
                .limit(60)
                .all()
            )
            recent_sales = list(reversed([r[0] for r in recent]))
            sku_dicts.append(
                {
                    "sku_id": s.sku_id,
                    "name": s.name,
                    "category": s.category,
                    "on_hand_stock": s.on_hand_stock,
                    "incoming_stock": s.incoming_stock,
                    "backlog": s.backlog,
                    "lead_time": s.lead_time,
                    "unit_cost": s.unit_cost,
                    "holding_cost": s.holding_cost,
                    "shortage_cost": s.shortage_cost,
                    "mu_d": s.mu_d,
                    "sigma_d": s.sigma_d,
                    "safety_stock": s.safety_stock,
                    "rop": s.rop,
                    "eoq": s.eoq,
                    "status": s.status,
                    "recent_sales": recent_sales,
                }
            )

        ctx = dict(disruption_context or {})
        ctx["suppliers_by_cat"] = suppliers_by_cat

        initial_state: SupplyChainState = {
            "disruption_context": ctx,
            "all_skus": sku_dicts,
            "flagged_skus": [],
            "forecast_updates": {},
            "proposed_orders": [],
            "created_pos": [],
            "agent_logs": [],
            "capacity_capped_count": 0,
            "summary": "",
        }

        final_state = self.graph.invoke(initial_state)

        # Persist SKU updates
        for sku_dict in final_state["all_skus"]:
            sku_obj = sku_map.get(sku_dict["sku_id"])
            fc_update = final_state["forecast_updates"].get(sku_dict["sku_id"])
            if sku_obj:
                sku_obj.status = sku_dict["status"]
                if fc_update:
                    sku_obj.mu_d = fc_update["mu_d"]
                    sku_obj.sigma_d = fc_update["sigma_d"]
                    sku_obj.safety_stock = fc_update["safety_stock"]
                    sku_obj.rop = fc_update["rop"]
                    sku_obj.eoq = fc_update["eoq"]

        # Avoid duplicate pending POs for the same SKU during repeated runs
        existing_pending_skus = {
            row[0]
            for row in db.query(PurchaseOrder.sku_id)
            .filter(PurchaseOrder.status == "PENDING_APPROVAL")
            .all()
        }

        persisted_pos: List[PurchaseOrder] = []
        for po_data in final_state["created_pos"]:
            if po_data["sku_id"] in existing_pending_skus and po_data["status"] == "PENDING_APPROVAL":
                continue
            po_obj = PurchaseOrder(**po_data)
            db.add(po_obj)
            persisted_pos.append(po_obj)
            if po_data["status"] == "AUTO_APPROVED":
                sku_obj = sku_map.get(po_data["sku_id"])
                if sku_obj:
                    sku_obj.incoming_stock += po_data["quantity"]

        for entry in final_state["agent_logs"]:
            db.add(
                AgentLog(
                    agent_name=entry["agent_name"],
                    sku_id=entry.get("sku_id"),
                    message=entry["message"],
                )
            )

        db.commit()
        for po in persisted_pos:
            db.refresh(po)

        return {
            "summary": final_state["summary"],
            "flagged_count": len(final_state["flagged_skus"]),
            "capacity_capped_count": final_state["capacity_capped_count"],
            "created_orders": len(persisted_pos),
            "orders": persisted_pos,
        }


def answer_copilot_query(db: Session, message: str) -> Dict[str, Any]:
    """Answer user supply chain queries grounded in live SQLite SKUs, POs, and AgentLogs."""
    skus = db.query(SKU).all()
    orders = db.query(PurchaseOrder).order_by(PurchaseOrder.created_at.desc()).limit(15).all()
    logs = db.query(AgentLog).order_by(AgentLog.timestamp.desc()).limit(10).all()

    critical = [s for s in skus if s.status == "CRITICAL"]
    low = [s for s in skus if s.status == "LOW_STOCK"]
    pending_pos = [o for o in orders if o.status == "PENDING_APPROVAL"]
    total_val = sum(s.on_hand_stock * s.unit_cost for s in skus)

    context_text = (
        f"Inventory Snapshot: {len(skus)} SKUs (${total_val:,.2f} total value), "
        f"{len(critical)} CRITICAL, {len(low)} LOW_STOCK.\n"
        f"Critical SKUs: {', '.join(f'{s.sku_id} ({s.name}: stock={s.on_hand_stock}, ROP={s.rop})' for s in critical[:6]) or 'None'}.\n"
        f"Pending POs ({len(pending_pos)}): {', '.join(f'{p.po_id} {p.sku_id} {p.quantity}u (${p.total_cost:,.2f})' for p in pending_pos[:6]) or 'None'}.\n"
        f"Latest Logs: {'; '.join(f'{l.agent_name}: {l.message}' for l in logs[:4])}."
    )

    llm_answer = invoke_groq_chat(
        COPILOT_SYSTEM_PROMPT,
        f"Context:\n{context_text}\n\nUser Question: {message}",
    )

    if llm_answer:
        return {"reply": llm_answer, "mode": "groq_llama3_70b"}

    # Deterministic grounded fallback
    q = message.lower()
    if any(k in q for k in ["critical", "stockout", "risk", "low"]):
        lines = [
            f"Live Risk Summary across **{len(skus)} SKUs** (${total_val:,.2f} on-hand): "
            f"**{len(critical)} CRITICAL** and **{len(low)} LOW_STOCK**."
        ]
        for s in (critical + low)[:6]:
            lines.append(
                f"- **{s.sku_id} ({s.name})**: On-hand `{s.on_hand_stock}u`, ROP `{s.rop}u`, Safety Stock `{s.safety_stock}u`, "
                f"Forecast `{s.mu_d}/d` ({s.status})."
            )
        reply = "\n".join(lines)
    elif any(k in q for k in ["po", "order", "approval", "hitl", "pending"]):
        lines = [f"There are **{len(pending_pos)} pending HITL Purchase Orders**:"]
        for p in pending_pos[:6]:
            lines.append(
                f"- **{p.po_id}** ({p.sku_id} — {p.sku_name}): `{p.quantity}u` from {p.supplier_name} (${p.total_cost:,.2f})."
            )
        if not pending_pos:
            lines.append("Run a Multi-Agent Cycle to evaluate stock and stage new Purchase Orders.")
        reply = "\n".join(lines)
    else:
        reply = (
            f"**Executive Supply Chain Status**\n"
            f"- **Catalog**: {len(skus)} SKUs (${total_val:,.2f} inventory value) — {len(critical)} Critical, {len(low)} Low Stock.\n"
            f"- **HITL Queue**: {len(pending_pos)} orders awaiting review.\n"
            f"- **Top Critical SKUs**: {', '.join(s.sku_id for s in critical[:5]) or 'None'}."
        )

    return {"reply": reply, "mode": "deterministic_fallback"}
