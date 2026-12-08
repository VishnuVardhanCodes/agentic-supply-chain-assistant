"""Pydantic v2 request and response schemas for the API."""

from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class DisruptionRequest(BaseModel):
    supplier_id: Optional[str] = Field(None, description="Supplier ID experiencing delay")
    delay_days: int = Field(5, ge=0, le=60, description="Additional delay days on supplier")
    demand_surge_pct: float = Field(40.0, ge=-50.0, le=300.0, description="Demand surge percentage")
    category: Optional[str] = Field(None, description="Optional category filter")


class PODecisionRequest(BaseModel):
    decision: str = Field(..., pattern="^(APPROVE|REJECT)$")
    manager_feedback: Optional[str] = Field(None, max_length=1000)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)


class ValidationReport(BaseModel):
    valid: bool
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    record_counts: Dict[str, int] = Field(default_factory=dict)


class SKUOut(BaseModel):
    sku_id: str
    name: str
    category: str
    on_hand_stock: int
    incoming_stock: int
    backlog: int
    lead_time: int
    unit_cost: float
    holding_cost: float
    shortage_cost: float
    mu_d: float
    sigma_d: float
    safety_stock: int
    rop: int
    eoq: int
    status: str

    model_config = {"from_attributes": True}


class SupplierOut(BaseModel):
    supplier_id: str
    name: str
    category: str
    unit_price: float
    lead_time: int
    moq: int
    reliability_score: float

    model_config = {"from_attributes": True}


class POOut(BaseModel):
    po_id: str
    sku_id: str
    sku_name: str
    supplier_id: str
    supplier_name: str
    runner_up_supplier: str
    quantity: int
    unit_cost: float
    total_cost: float
    expected_delivery: str
    status: str
    cot_rationale: str
    manager_feedback: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class AgentLogOut(BaseModel):
    id: int
    timestamp: datetime
    agent_name: str
    sku_id: Optional[str] = None
    message: str

    model_config = {"from_attributes": True}
