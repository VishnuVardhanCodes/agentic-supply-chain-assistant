"""Typed LangGraph state definition for the 4-node replenishment pipeline."""

from typing import Any, Dict, List, Optional, TypedDict


class SupplyChainState(TypedDict):
    disruption_context: Dict[str, Any]
    all_skus: List[Dict[str, Any]]
    flagged_skus: List[Dict[str, Any]]
    forecast_updates: Dict[str, Dict[str, Any]]
    proposed_orders: List[Dict[str, Any]]
    created_pos: List[Dict[str, Any]]
    agent_logs: List[Dict[str, Any]]
    capacity_capped_count: int
    summary: str
