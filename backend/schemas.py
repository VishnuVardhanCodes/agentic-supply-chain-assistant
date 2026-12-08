"""Pydantic request and response schemas for API endpoints."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    app_name: str
    environment: str
    llm_mode: str
    sku_count: int
    supplier_count: int
    pending_orders: int
    timestamp: datetime


class SupplierBase(BaseModel):
    code: str = Field(..., min_length=2, max_length=32)
    name: str = Field(..., min_length=2, max_length=120)
    region: str = Field(..., min_length=2, max_length=80)
    contact_email: str
    avg_lead_time_days: float = Field(..., ge=1.0, le=120.0)
    lead_time_std_days: float = Field(1.5, ge=0.0, le=30.0)
    reliability_score: float = Field(0.95, ge=0.1, le=1.0)
    on_time_rate: float = Field(0.93, ge=0.1, le=1.0)
    payment_terms: str = "Net 30"


class SupplierCreate(SupplierBase):
    pass


class SupplierOut(SupplierBase):
    id: int
    active: bool
    sku_count: int = 0

    model_config = {"from_attributes": True}


class SKUOut(BaseModel):
    id: int
    sku_code: str
    name: str
    category: str
    warehouse: str
    supplier_id: int
    supplier_name: str
    supplier_code: str
    current_stock: int
    in_transit_stock: int
    reserved_stock: int
    available_stock: int
    unit_cost: float
    selling_price: float
    holding_cost_rate: float
    ordering_cost: float
    lead_time_days: float
    service_level_target: float
    moq: int
    shelf_life_days: Optional[int] = None
    abc_class: str
    safety_stock: int
    reorder_point: int
    eoq: int
    avg_daily_demand: float
    demand_std_dev: float
    days_of_supply: float
    stock_status: str
    inventory_value: float

    model_config = {"from_attributes": True}


class SKUCreate(BaseModel):
    sku_code: str
    name: str
    category: str
    warehouse: str = "US-East-DC"
    supplier_id: int
    current_stock: int = Field(0, ge=0)
    in_transit_stock: int = Field(0, ge=0)
    unit_cost: float = Field(..., gt=0)
    selling_price: float = Field(..., gt=0)
    lead_time_days: float = Field(7.0, ge=1.0)
    service_level_target: float = Field(0.95, ge=0.5, le=0.999)
    moq: int = Field(10, ge=1)
    avg_daily_demand: float = Field(10.0, gt=0)
    demand_std_dev: float = Field(2.5, ge=0.0)


class ForecastPoint(BaseModel):
    date: str
    actual: Optional[float] = None
    forecast: Optional[float] = None
    lower_bound: Optional[float] = None
    upper_bound: Optional[float] = None


class SKUDetailResponse(BaseModel):
    sku: SKUOut
    forecast_horizon_days: int
    model_used: str
    mape: float
    trend_direction: str
    seasonality_strength: float
    projected_stockout_date: Optional[str] = None
    recommended_order_qty: int
    math_breakdown: Dict[str, Any]
    history_and_forecast: List[ForecastPoint]
    recent_orders: List[Dict[str, Any]]


class PurchaseOrderOut(BaseModel):
    id: int
    po_number: str
    sku_id: int
    sku_code: str
    sku_name: str
    category: str
    supplier_id: int
    supplier_name: str
    current_stock: int
    reorder_point: int
    recommended_qty: int
    approved_qty: Optional[int] = None
    unit_cost: float
    total_cost: float
    status: str
    urgency: str
    confidence_score: float
    expected_delivery_days: float
    ai_rationale: str
    risk_flags: List[str]
    reviewer_note: Optional[str] = None
    reviewed_by: Optional[str] = None
    created_at: datetime
    reviewed_at: Optional[datetime] = None


class OrderDecisionRequest(BaseModel):
    decision: str = Field(..., pattern="^(APPROVE|MODIFY|REJECT)$")
    approved_qty: Optional[int] = Field(None, ge=1)
    reviewer_note: Optional[str] = None
    reviewed_by: str = "Supply Chain Manager"


class AgentLogOut(BaseModel):
    id: int
    run_id: str
    agent_name: str
    step: str
    severity: str
    sku_code: Optional[str] = None
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class DashboardSummaryResponse(BaseModel):
    kpis: Dict[str, Any]
    status_breakdown: List[Dict[str, Any]]
    category_value_breakdown: List[Dict[str, Any]]
    abc_breakdown: List[Dict[str, Any]]
    demand_vs_stock_series: List[Dict[str, Any]]
    critical_skus: List[SKUOut]
    recent_logs: List[AgentLogOut]


class AgentRunRequest(BaseModel):
    sku_codes: Optional[List[str]] = None
    service_level_override: Optional[float] = Field(None, ge=0.8, le=0.999)
    auto_approve_low_risk: bool = False
    trigger_source: str = "manual_dashboard"


class AgentRunResponse(BaseModel):
    run_id: str
    status: str
    skus_analyzed: int
    anomalies_detected: int
    orders_generated: int
    auto_approved_orders: int
    total_recommended_spend: float
    summary: str
    logs: List[AgentLogOut]
    generated_orders: List[PurchaseOrderOut]


class SimulationRequest(BaseModel):
    scenario_name: str = "Peak Season + Port Delay Stress Test"
    demand_multiplier: float = Field(1.35, ge=0.3, le=4.0)
    lead_time_delta_days: float = Field(4.0, ge=-5.0, le=45.0)
    service_level_target: float = Field(0.97, ge=0.80, le=0.999)
    supplier_outage_code: Optional[str] = None
    category_filter: Optional[str] = None
    budget_cap: Optional[float] = Field(None, gt=0)


class SimulationSKUResult(BaseModel):
    sku_code: str
    name: str
    category: str
    current_stock: int
    baseline_rop: int
    simulated_rop: int
    baseline_safety_stock: int
    simulated_safety_stock: int
    baseline_dos: float
    simulated_dos: float
    projected_shortfall_units: int
    recommended_buffer_order_qty: int
    estimated_order_cost: float
    risk_level: str


class SimulationResponse(BaseModel):
    simulation_id: int
    scenario_name: str
    parameters: Dict[str, Any]
    aggregate_metrics: Dict[str, Any]
    sku_impacts: List[SimulationSKUResult]
    ai_executive_brief: str


class CopilotChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    session_id: str = "default"
    include_memory: bool = True


class CopilotChatResponse(BaseModel):
    reply: str
    session_id: str
    referenced_skus: List[str]
    memory_hits: List[Dict[str, Any]]
    suggested_actions: List[str]
    mode: str
