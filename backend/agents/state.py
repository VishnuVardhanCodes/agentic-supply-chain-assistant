"""LangGraph shared state definitions for the multi-agent supply chain workflow."""

from typing import Any, Dict, List, Optional, TypedDict


class AgentStepLog(TypedDict):
    agent_name: str
    step: str
    severity: str
    sku_code: Optional[str]
    message: str
    details: Dict[str, Any]


class ProposedOrderItem(TypedDict):
    sku_id: int
    sku_code: str
    sku_name: str
    supplier_id: int
    supplier_name: str
    recommended_qty: int
    unit_cost: float
    total_cost: float
    urgency: str
    confidence_score: float
    expected_delivery_days: float
    ai_rationale: str
    risk_flags: List[str]
    auto_approved: bool


class SupplyChainAgentState(TypedDict):
    run_id: str
    trigger_source: str
    service_level_override: Optional[float]
    auto_approve_low_risk: bool

    # Input snapshot per SKU
    sku_inputs: List[Dict[str, Any]]

    # Intermediate multi-agent artifacts
    validation_results: Dict[str, Dict[str, Any]]
    forecast_results: Dict[str, Dict[str, Any]]
    optimization_results: Dict[str, Dict[str, Any]]
    proposed_orders: List[ProposedOrderItem]

    # Audit trail & summary
    logs: List[AgentStepLog]
    anomalies_detected: int
    executive_summary: str
