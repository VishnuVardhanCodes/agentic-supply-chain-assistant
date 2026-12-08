"""FastAPI backend entrypoint for AI-Powered Inventory and Supply Chain Management Assistant."""

import csv
import io
import json
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from agents.graph import SupplyChainAgentOrchestrator, SupplyChainCopilot
from agents.simulator import SupplyChainSimulator
from config import get_settings
from data_generator import seed_database_if_empty
from database import (
    AgentLog,
    PurchaseOrder,
    SKU,
    SalesRecord,
    SessionLocal,
    SimulationRun,
    Supplier,
    get_db,
    init_db,
)
from schemas import (
    AgentLogOut,
    AgentRunRequest,
    AgentRunResponse,
    CopilotChatRequest,
    CopilotChatResponse,
    DashboardSummaryResponse,
    HealthResponse,
    OrderDecisionRequest,
    PurchaseOrderOut,
    SKUCreate,
    SKUDetailResponse,
    SKUOut,
    SimulationRequest,
    SimulationResponse,
    SupplierCreate,
    SupplierOut,
)
from tools.forecaster import DemandForecaster
from tools.inventory_math import InventoryMathEngine
from tools.validator import DataValidator
from tools.vector_memory import SupplyChainVectorMemory
from utils.exporter import export_inventory_csv, export_orders_csv

settings = get_settings()
orchestrator = SupplyChainAgentOrchestrator()
copilot = SupplyChainCopilot()


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize SQLite schema and seed realistic enterprise supply chain data on startup."""
    init_db()
    db = SessionLocal()
    try:
        seed_database_if_empty(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="Enterprise Multi-Agent Inventory Optimization, HITL Procurement & Supply Chain Digital Twin API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _serialize_sku(sku: SKU) -> SKUOut:
    available = max(0, sku.current_stock - sku.reserved_stock)
    return SKUOut(
        id=sku.id,
        sku_code=sku.sku_code,
        name=sku.name,
        category=sku.category,
        warehouse=sku.warehouse,
        supplier_id=sku.supplier_id,
        supplier_name=sku.supplier.name if sku.supplier else "Unknown",
        supplier_code=sku.supplier.code if sku.supplier else "N/A",
        current_stock=sku.current_stock,
        in_transit_stock=sku.in_transit_stock,
        reserved_stock=sku.reserved_stock,
        available_stock=available,
        unit_cost=sku.unit_cost,
        selling_price=sku.selling_price,
        holding_cost_rate=sku.holding_cost_rate,
        ordering_cost=sku.ordering_cost,
        lead_time_days=sku.lead_time_days,
        service_level_target=sku.service_level_target,
        moq=sku.moq,
        shelf_life_days=sku.shelf_life_days,
        abc_class=sku.abc_class,
        safety_stock=sku.safety_stock,
        reorder_point=sku.reorder_point,
        eoq=sku.eoq,
        avg_daily_demand=sku.avg_daily_demand,
        demand_std_dev=sku.demand_std_dev,
        days_of_supply=sku.days_of_supply,
        stock_status=sku.stock_status,
        inventory_value=round(sku.current_stock * sku.unit_cost, 2),
    )


def _serialize_po(po: PurchaseOrder) -> PurchaseOrderOut:
    try:
        flags = json.loads(po.risk_flags or "[]")
    except json.JSONDecodeError:
        flags = []
    return PurchaseOrderOut(
        id=po.id,
        po_number=po.po_number,
        sku_id=po.sku_id,
        sku_code=po.sku.sku_code if po.sku else "",
        sku_name=po.sku.name if po.sku else "",
        category=po.sku.category if po.sku else "",
        supplier_id=po.supplier_id,
        supplier_name=po.supplier.name if po.supplier else "",
        current_stock=po.sku.current_stock if po.sku else 0,
        reorder_point=po.sku.reorder_point if po.sku else 0,
        recommended_qty=po.recommended_qty,
        approved_qty=po.approved_qty,
        unit_cost=po.unit_cost,
        total_cost=po.total_cost,
        status=po.status,
        urgency=po.urgency,
        confidence_score=po.confidence_score,
        expected_delivery_days=po.expected_delivery_days,
        ai_rationale=po.ai_rationale,
        risk_flags=flags,
        reviewer_note=po.reviewer_note,
        reviewed_by=po.reviewed_by,
        created_at=po.created_at,
        reviewed_at=po.reviewed_at,
    )


def _serialize_log(log_row: AgentLog) -> AgentLogOut:
    try:
        details = json.loads(log_row.details_json or "{}")
    except json.JSONDecodeError:
        details = {}
    return AgentLogOut(
        id=log_row.id,
        run_id=log_row.run_id,
        agent_name=log_row.agent_name,
        step=log_row.step,
        severity=log_row.severity,
        sku_code=log_row.sku_code,
        message=log_row.message,
        details=details,
        created_at=log_row.created_at,
    )


@app.get("/", tags=["System"])
def root() -> Dict[str, Any]:
    """Root endpoint returning service metadata and status."""
    return {
        "service": settings.APP_NAME,
        "status": "running",
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health", response_model=HealthResponse, tags=["System"])
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    """Return service health, LLM mode, and live table counts."""
    return HealthResponse(
        status="healthy",
        app_name=settings.APP_NAME,
        environment=settings.APP_ENV,
        llm_mode="openai" if settings.has_llm_key else "local_deterministic_ai",
        sku_count=db.query(SKU).count(),
        supplier_count=db.query(Supplier).count(),
        pending_orders=db.query(PurchaseOrder).filter(PurchaseOrder.status == "PENDING_APPROVAL").count(),
        timestamp=datetime.now(timezone.utc),
    )


@app.get("/api/dashboard/summary", response_model=DashboardSummaryResponse, tags=["Dashboard"])
def get_dashboard_summary(db: Session = Depends(get_db)) -> DashboardSummaryResponse:
    """Aggregate KPIs, breakdowns, critical SKUs, and live agent logs for executive dashboard."""
    skus = db.query(SKU).all()
    pending_pos = db.query(PurchaseOrder).filter(PurchaseOrder.status == "PENDING_APPROVAL").all()
    approved_pos = db.query(PurchaseOrder).filter(PurchaseOrder.status == "APPROVED").all()
    logs = db.query(AgentLog).order_by(AgentLog.id.desc()).limit(20).all()

    total_inventory_value = sum(s.current_stock * s.unit_cost for s in skus)
    total_retail_value = sum(s.current_stock * s.selling_price for s in skus)
    critical_count = sum(1 for s in skus if s.stock_status == "CRITICAL")
    low_count = sum(1 for s in skus if s.stock_status == "LOW")
    healthy_count = sum(1 for s in skus if s.stock_status == "HEALTHY")
    overstock_count = sum(1 for s in skus if s.stock_status == "OVERSTOCK")

    avg_dos = round(sum(s.days_of_supply for s in skus) / max(1, len(skus)), 1)
    fill_rate_est = round(
        max(78.0, min(99.6, 100.0 - (critical_count * 2.1 + low_count * 0.7))), 1
    )
    overstock_capital = sum(
        max(0, s.current_stock - s.reorder_point) * s.unit_cost
        for s in skus
        if s.stock_status == "OVERSTOCK"
    )

    kpis = {
        "total_skus": len(skus),
        "total_inventory_value": round(total_inventory_value, 2),
        "total_retail_value": round(total_retail_value, 2),
        "critical_skus": critical_count,
        "low_skus": low_count,
        "overstock_skus": overstock_count,
        "healthy_skus": healthy_count,
        "pending_hitl_orders": len(pending_pos),
        "pending_po_value": round(sum(p.total_cost for p in pending_pos), 2),
        "approved_po_count": len(approved_pos),
        "avg_days_of_supply": avg_dos,
        "estimated_service_level": fill_rate_est,
        "excess_working_capital": round(overstock_capital, 2),
    }

    status_breakdown = [
        {"name": "Healthy", "value": healthy_count, "color": "#10b981"},
        {"name": "Low", "value": low_count, "color": "#f59e0b"},
        {"name": "Critical", "value": critical_count, "color": "#ef4444"},
        {"name": "Overstock", "value": overstock_count, "color": "#6366f1"},
    ]

    cat_totals: Dict[str, Dict[str, float]] = {}
    for s in skus:
        bucket = cat_totals.setdefault(s.category, {"category": s.category, "value": 0.0, "units": 0})
        bucket["value"] = round(bucket["value"] + s.current_stock * s.unit_cost, 2)
        bucket["units"] += s.current_stock

    abc_counts: Dict[str, Dict[str, Any]] = {
        "A": {"abc_class": "Class A", "skus": 0, "value": 0.0},
        "B": {"abc_class": "Class B", "skus": 0, "value": 0.0},
        "C": {"abc_class": "Class C", "skus": 0, "value": 0.0},
    }
    for s in skus:
        entry = abc_counts.setdefault(s.abc_class, {"abc_class": f"Class {s.abc_class}", "skus": 0, "value": 0.0})
        entry["skus"] += 1
        entry["value"] = round(entry["value"] + s.current_stock * s.unit_cost, 2)

    # Aggregate last 14 days portfolio demand vs replenishment capacity
    recent_sales = db.query(SalesRecord).all()
    date_totals: Dict[str, int] = {}
    for rec in recent_sales:
        date_totals[rec.date] = date_totals.get(rec.date, 0) + rec.units_sold
    sorted_dates = sorted(date_totals.keys())[-14:]
    demand_series = [
        {
            "date": d[5:],
            "total_units_sold": date_totals[d],
            "avg_target": round(sum(s.avg_daily_demand for s in skus), 1),
        }
        for d in sorted_dates
    ]

    priority_skus = sorted(
        skus,
        key=lambda x: (
            0 if x.stock_status == "CRITICAL" else 1 if x.stock_status == "LOW" else 2,
            x.days_of_supply,
        ),
    )[:8]

    return DashboardSummaryResponse(
        kpis=kpis,
        status_breakdown=status_breakdown,
        category_value_breakdown=list(cat_totals.values()),
        abc_breakdown=list(abc_counts.values()),
        demand_vs_stock_series=demand_series,
        critical_skus=[_serialize_sku(s) for s in priority_skus],
        recent_logs=[_serialize_log(l) for l in logs],
    )


@app.get("/api/skus", response_model=List[SKUOut], tags=["Inventory"])
def list_skus(
    status: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
) -> List[SKUOut]:
    """List inventory SKUs with optional status, category, and text filters."""
    query = db.query(SKU)
    if status and status != "ALL":
        query = query.filter(SKU.stock_status == status)
    if category and category != "ALL":
        query = query.filter(SKU.category == category)
    skus = query.order_by(SKU.days_of_supply.asc()).all()

    if search:
        term = search.lower().strip()
        skus = [
            s
            for s in skus
            if term in s.sku_code.lower() or term in s.name.lower() or term in s.category.lower()
        ]
    return [_serialize_sku(s) for s in skus]


@app.post("/api/skus", response_model=SKUOut, tags=["Inventory"])
def create_sku(payload: SKUCreate, db: Session = Depends(get_db)) -> SKUOut:
    """Create a new SKU and compute initial inventory optimization metrics."""
    if db.query(SKU).filter(SKU.sku_code == payload.sku_code).first():
        raise HTTPException(status_code=400, detail=f"SKU code '{payload.sku_code}' already exists.")
    supplier = db.query(Supplier).filter(Supplier.id == payload.supplier_id).first()
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found.")

    metrics = InventoryMathEngine.compute_policy_metrics(
        current_stock=payload.current_stock,
        in_transit_stock=payload.in_transit_stock,
        reserved_stock=0,
        avg_daily_demand=payload.avg_daily_demand,
        demand_std_dev=max(0.5, payload.demand_std_dev),
        lead_time_days=payload.lead_time_days,
        lead_time_std_days=supplier.lead_time_std_days,
        unit_cost=payload.unit_cost,
        holding_cost_rate=settings.DEFAULT_HOLDING_COST_RATE,
        ordering_cost=settings.DEFAULT_ORDERING_COST,
        service_level_target=payload.service_level_target,
        moq=payload.moq,
    )

    sku = SKU(
        sku_code=payload.sku_code,
        name=payload.name,
        category=payload.category,
        warehouse=payload.warehouse,
        supplier_id=payload.supplier_id,
        current_stock=payload.current_stock,
        in_transit_stock=payload.in_transit_stock,
        unit_cost=payload.unit_cost,
        selling_price=payload.selling_price,
        holding_cost_rate=settings.DEFAULT_HOLDING_COST_RATE,
        ordering_cost=settings.DEFAULT_ORDERING_COST,
        lead_time_days=payload.lead_time_days,
        service_level_target=payload.service_level_target,
        moq=payload.moq,
        safety_stock=metrics["safety_stock"],
        reorder_point=metrics["reorder_point"],
        eoq=metrics["eoq"],
        avg_daily_demand=payload.avg_daily_demand,
        demand_std_dev=max(0.5, payload.demand_std_dev),
        days_of_supply=metrics["days_of_supply"],
        stock_status=metrics["stock_status"],
    )
    db.add(sku)
    db.commit()
    db.refresh(sku)
    return _serialize_sku(sku)


@app.get("/api/skus/export/csv", tags=["Inventory"])
def download_inventory_csv(db: Session = Depends(get_db)):
    """Export complete inventory policy snapshot as downloadable CSV."""
    skus = db.query(SKU).order_by(SKU.sku_code).all()
    csv_text = export_inventory_csv(skus)
    return StreamingResponse(
        io.StringIO(csv_text),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=inventory_snapshot.csv"},
    )


@app.post("/api/skus/upload-csv", tags=["Inventory"])
async def upload_skus_csv(file: UploadFile = File(...), db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Bulk ingest or update SKUs from an uploaded CSV file with strict schema validation."""
    raw = await file.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="Uploaded CSV must be UTF-8 encoded.")

    reader = csv.DictReader(io.StringIO(text))
    rows = list(reader)
    validation = DataValidator.validate_csv_rows(rows)
    if not validation["valid"]:
        raise HTTPException(status_code=400, detail=validation.get("error") or "; ".join(validation["errors"]))

    default_supplier = db.query(Supplier).first()
    if not default_supplier:
        raise HTTPException(status_code=400, detail="No suppliers exist in database.")

    created = 0
    updated = 0
    for row in validation["valid_rows"]:
        existing = db.query(SKU).filter(SKU.sku_code == row["sku_code"]).first()
        metrics = InventoryMathEngine.compute_policy_metrics(
            current_stock=row["current_stock"],
            in_transit_stock=row["in_transit_stock"],
            reserved_stock=0,
            avg_daily_demand=row["avg_daily_demand"],
            demand_std_dev=max(1.0, row["avg_daily_demand"] * 0.22),
            lead_time_days=row["lead_time_days"],
            lead_time_std_days=default_supplier.lead_time_std_days,
            unit_cost=row["unit_cost"],
            holding_cost_rate=settings.DEFAULT_HOLDING_COST_RATE,
            ordering_cost=settings.DEFAULT_ORDERING_COST,
            service_level_target=settings.DEFAULT_SERVICE_LEVEL,
            moq=row["moq"],
        )
        if existing:
            existing.name = row["name"]
            existing.category = row["category"]
            existing.current_stock = row["current_stock"]
            existing.in_transit_stock = row["in_transit_stock"]
            existing.unit_cost = row["unit_cost"]
            existing.selling_price = row["selling_price"]
            existing.safety_stock = metrics["safety_stock"]
            existing.reorder_point = metrics["reorder_point"]
            existing.eoq = metrics["eoq"]
            existing.days_of_supply = metrics["days_of_supply"]
            existing.stock_status = metrics["stock_status"]
            updated += 1
        else:
            db.add(
                SKU(
                    sku_code=row["sku_code"],
                    name=row["name"],
                    category=row["category"],
                    warehouse=row["warehouse"],
                    supplier_id=default_supplier.id,
                    current_stock=row["current_stock"],
                    in_transit_stock=row["in_transit_stock"],
                    unit_cost=row["unit_cost"],
                    selling_price=row["selling_price"],
                    lead_time_days=row["lead_time_days"],
                    moq=row["moq"],
                    avg_daily_demand=row["avg_daily_demand"],
                    demand_std_dev=max(1.0, row["avg_daily_demand"] * 0.22),
                    safety_stock=metrics["safety_stock"],
                    reorder_point=metrics["reorder_point"],
                    eoq=metrics["eoq"],
                    days_of_supply=metrics["days_of_supply"],
                    stock_status=metrics["stock_status"],
                )
            )
            created += 1

    db.commit()
    return {
        "status": "success",
        "created": created,
        "updated": updated,
        "warnings": validation["errors"],
    }


@app.get("/api/skus/{sku_code}", response_model=SKUDetailResponse, tags=["Inventory"])
def get_sku_detail(
    sku_code: str,
    horizon_days: int = Query(30, ge=7, le=90),
    db: Session = Depends(get_db),
) -> SKUDetailResponse:
    """Retrieve deep SKU analytics, 30-day Holt-Winters forecast, and math breakdown."""
    sku = db.query(SKU).filter(SKU.sku_code == sku_code).first()
    if not sku:
        raise HTTPException(status_code=404, detail=f"SKU '{sku_code}' not found.")

    records = (
        db.query(SalesRecord)
        .filter(SalesRecord.sku_id == sku.id)
        .order_by(SalesRecord.date.asc())
        .all()
    )
    series_check = DataValidator.inspect_demand_series(
        [r.units_sold for r in records], [r.stockout_flag for r in records]
    )
    forecast = DemandForecaster.forecast_demand(
        dates=[r.date for r in records],
        demand_series=series_check["cleaned_series"],
        horizon_days=horizon_days,
    )
    math_metrics = InventoryMathEngine.compute_policy_metrics(
        current_stock=sku.current_stock,
        in_transit_stock=sku.in_transit_stock,
        reserved_stock=sku.reserved_stock,
        avg_daily_demand=forecast["avg_daily_forecast"],
        demand_std_dev=forecast["demand_std_dev"],
        lead_time_days=sku.lead_time_days,
        lead_time_std_days=sku.supplier.lead_time_std_days if sku.supplier else 1.5,
        unit_cost=sku.unit_cost,
        holding_cost_rate=sku.holding_cost_rate,
        ordering_cost=sku.ordering_cost,
        service_level_target=sku.service_level_target,
        moq=sku.moq,
        shelf_life_days=sku.shelf_life_days,
    )

    recent_orders = (
        db.query(PurchaseOrder)
        .filter(PurchaseOrder.sku_id == sku.id)
        .order_by(PurchaseOrder.created_at.desc())
        .limit(5)
        .all()
    )

    return SKUDetailResponse(
        sku=_serialize_sku(sku),
        forecast_horizon_days=horizon_days,
        model_used=forecast["model_used"],
        mape=forecast["mape"],
        trend_direction=forecast["trend_direction"],
        seasonality_strength=forecast["seasonality_strength"],
        projected_stockout_date=math_metrics["projected_stockout_date"],
        recommended_order_qty=math_metrics["recommended_order_qty"],
        math_breakdown={
            "z_score": math_metrics["z_score"],
            "lead_time_demand": math_metrics["lead_time_demand"],
            "inventory_position": math_metrics["inventory_position"],
            "safety_stock": math_metrics["safety_stock"],
            "reorder_point": math_metrics["reorder_point"],
            "eoq": math_metrics["eoq"],
            "data_quality_score": series_check["quality_score"],
            "imputed_stockout_days": series_check["stockout_days"],
        },
        history_and_forecast=forecast["forecast_points"],
        recent_orders=[
            {
                "po_number": po.po_number,
                "status": po.status,
                "recommended_qty": po.recommended_qty,
                "approved_qty": po.approved_qty,
                "total_cost": po.total_cost,
                "created_at": po.created_at.isoformat(),
            }
            for po in recent_orders
        ],
    )


@app.get("/api/suppliers", response_model=List[SupplierOut], tags=["Suppliers"])
def list_suppliers(db: Session = Depends(get_db)) -> List[SupplierOut]:
    """List all suppliers with lead-time, reliability, and SKU count."""
    suppliers = db.query(Supplier).order_by(Supplier.name).all()
    results: List[SupplierOut] = []
    for sup in suppliers:
        results.append(
            SupplierOut(
                id=sup.id,
                code=sup.code,
                name=sup.name,
                region=sup.region,
                contact_email=sup.contact_email,
                avg_lead_time_days=sup.avg_lead_time_days,
                lead_time_std_days=sup.lead_time_std_days,
                reliability_score=sup.reliability_score,
                on_time_rate=sup.on_time_rate,
                payment_terms=sup.payment_terms,
                active=sup.active,
                sku_count=len(sup.skus),
            )
        )
    return results


@app.post("/api/suppliers", response_model=SupplierOut, tags=["Suppliers"])
def create_supplier(payload: SupplierCreate, db: Session = Depends(get_db)) -> SupplierOut:
    """Register a new supplier into the supply chain master directory."""
    if db.query(Supplier).filter(Supplier.code == payload.code).first():
        raise HTTPException(status_code=400, detail=f"Supplier code '{payload.code}' already exists.")
    sup = Supplier(**payload.model_dump())
    db.add(sup)
    db.commit()
    db.refresh(sup)
    return SupplierOut(
        id=sup.id,
        code=sup.code,
        name=sup.name,
        region=sup.region,
        contact_email=sup.contact_email,
        avg_lead_time_days=sup.avg_lead_time_days,
        lead_time_std_days=sup.lead_time_std_days,
        reliability_score=sup.reliability_score,
        on_time_rate=sup.on_time_rate,
        payment_terms=sup.payment_terms,
        active=sup.active,
        sku_count=0,
    )


@app.get("/api/orders", response_model=List[PurchaseOrderOut], tags=["HITL Procurement"])
def list_orders(status: Optional[str] = Query(None), db: Session = Depends(get_db)) -> List[PurchaseOrderOut]:
    """List purchase orders filtered optionally by HITL approval status."""
    query = db.query(PurchaseOrder)
    if status and status != "ALL":
        query = query.filter(PurchaseOrder.status == status)
    orders = query.order_by(PurchaseOrder.created_at.desc()).all()
    return [_serialize_po(po) for po in orders]


@app.get("/api/orders/export/csv", tags=["HITL Procurement"])
def download_orders_csv(db: Session = Depends(get_db)):
    """Export all purchase orders to CSV for ERP ingestion."""
    orders = db.query(PurchaseOrder).order_by(PurchaseOrder.created_at.desc()).all()
    csv_text = export_orders_csv(orders)
    return StreamingResponse(
        io.StringIO(csv_text),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=purchase_orders.csv"},
    )


@app.post("/api/orders/{order_id}/decision", response_model=PurchaseOrderOut, tags=["HITL Procurement"])
def decide_order(
    order_id: int,
    payload: OrderDecisionRequest,
    db: Session = Depends(get_db),
) -> PurchaseOrderOut:
    """Human-in-the-Loop approval, quantity modification, or rejection of a staged PO."""
    po = db.query(PurchaseOrder).filter(PurchaseOrder.id == order_id).first()
    if not po:
        raise HTTPException(status_code=404, detail="Purchase order not found.")
    if po.status != "PENDING_APPROVAL":
        raise HTTPException(status_code=400, detail=f"Order already processed with status '{po.status}'.")

    memory = SupplyChainVectorMemory()

    if payload.decision == "APPROVE":
        final_qty = po.recommended_qty
        po.status = "APPROVED"
        po.approved_qty = final_qty
        po.total_cost = round(final_qty * po.unit_cost, 2)
        if po.sku:
            po.sku.in_transit_stock += final_qty
    elif payload.decision == "MODIFY":
        if not payload.approved_qty:
            raise HTTPException(status_code=400, detail="approved_qty is required when decision is MODIFY.")
        final_qty = payload.approved_qty
        po.status = "APPROVED"
        po.approved_qty = final_qty
        po.total_cost = round(final_qty * po.unit_cost, 2)
        if po.sku:
            po.sku.in_transit_stock += final_qty
    else:
        po.status = "REJECTED"
        po.approved_qty = 0

    po.reviewer_note = payload.reviewer_note
    po.reviewed_by = payload.reviewed_by
    po.reviewed_at = datetime.now(timezone.utc)

    db.add(
        AgentLog(
            run_id=f"hitl_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}",
            agent_name="HITLGovernanceGate",
            step=f"order_{payload.decision.lower()}",
            severity="INFO" if po.status == "APPROVED" else "WARN",
            sku_code=po.sku.sku_code if po.sku else None,
            message=(
                f"{payload.reviewed_by} {po.status} {po.po_number} "
                f"(Qty: {po.approved_qty}, Value: ${po.total_cost:,.2f}). "
                f"{f'Note: {payload.reviewer_note}' if payload.reviewer_note else ''}"
            ).strip(),
            details_json=json.dumps({"po_number": po.po_number, "decision": payload.decision}),
        )
    )

    memory.add_memory(
        text=(
            f"HITL Decision on {po.po_number} ({po.sku.sku_code if po.sku else ''}): "
            f"{payload.decision} by {payload.reviewed_by}, qty={po.approved_qty}. "
            f"Note: {payload.reviewer_note or 'None'}"
        ),
        category="hitl_feedback",
        sku_code=po.sku.sku_code if po.sku else None,
    )

    db.commit()
    db.refresh(po)
    return _serialize_po(po)


@app.post("/api/agents/run", response_model=AgentRunResponse, tags=["Multi-Agent AI"])
def run_multi_agent_pipeline(
    payload: AgentRunRequest,
    db: Session = Depends(get_db),
) -> AgentRunResponse:
    """Execute the 4-node LangGraph supply chain multi-agent pipeline."""
    result = orchestrator.run_pipeline(
        db=db,
        sku_codes=payload.sku_codes,
        service_level_override=payload.service_level_override,
        auto_approve_low_risk=payload.auto_approve_low_risk,
        trigger_source=payload.trigger_source,
    )
    return AgentRunResponse(
        run_id=result["run_id"],
        status=result["status"],
        skus_analyzed=result["skus_analyzed"],
        anomalies_detected=result["anomalies_detected"],
        orders_generated=result["orders_generated"],
        auto_approved_orders=result["auto_approved_orders"],
        total_recommended_spend=result["total_recommended_spend"],
        summary=result["summary"],
        logs=[_serialize_log(l) for l in result["logs"]],
        generated_orders=[_serialize_po(po) for po in result["generated_orders"]],
    )


@app.get("/api/agents/logs", response_model=List[AgentLogOut], tags=["Multi-Agent AI"])
def get_agent_logs(limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)) -> List[AgentLogOut]:
    """Fetch recent multi-agent execution and HITL governance audit logs."""
    logs = db.query(AgentLog).order_by(AgentLog.id.desc()).limit(limit).all()
    return [_serialize_log(l) for l in logs]


@app.post("/api/simulator/run", response_model=SimulationResponse, tags=["Digital Twin Simulator"])
def run_what_if_simulation(
    payload: SimulationRequest,
    db: Session = Depends(get_db),
) -> SimulationResponse:
    """Run a supply chain stress-test simulation and return SKU-level risk impacts."""
    result = SupplyChainSimulator.run_simulation(db=db, req=payload)
    return SimulationResponse(**result)


@app.get("/api/simulator/history", tags=["Digital Twin Simulator"])
def list_simulation_history(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    """Retrieve previously executed supply chain simulation scenarios."""
    runs = db.query(SimulationRun).order_by(SimulationRun.created_at.desc()).limit(10).all()
    return [
        {
            "id": r.id,
            "scenario_name": r.scenario_name,
            "demand_multiplier": r.demand_multiplier,
            "lead_time_delta_days": r.lead_time_delta_days,
            "service_level_target": r.service_level_target,
            "supplier_outage_code": r.supplier_outage_code,
            "budget_cap": r.budget_cap,
            "summary": json.loads(r.summary_json or "{}"),
            "created_at": r.created_at.isoformat(),
        }
        for r in runs
    ]


@app.post("/api/copilot/chat", response_model=CopilotChatResponse, tags=["AI Copilot"])
def chat_with_copilot(
    payload: CopilotChatRequest,
    db: Session = Depends(get_db),
) -> CopilotChatResponse:
    """Ask natural-language supply chain questions grounded in live SQL + vector memory."""
    result = copilot.answer(
        db=db,
        message=payload.message,
        session_id=payload.session_id,
        include_memory=payload.include_memory,
    )
    return CopilotChatResponse(**result)


@app.post("/api/data/reseed", tags=["System"])
def reseed_demo_data(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Reset and regenerate clean realistic demo inventory, suppliers, and POs."""
    counts = seed_database_if_empty(db, force_reseed=True)
    return {"status": "reseeded", "counts": counts}
