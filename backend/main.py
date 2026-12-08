"""FastAPI backend application for AI-Powered Inventory and Supply Chain Management Assistant."""

import io
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from sqlalchemy.orm import Session

import config
from agents.graph import SupplyChainWorkflow, answer_copilot_query
from agents.simulator import run_benchmark_simulation
from data_generator import seed_demo_data
from database import (
    AgentLog,
    PurchaseOrder,
    SKU,
    SalesHistory,
    SessionLocal,
    Supplier,
    get_db,
    init_db,
)
from schemas import (
    AgentLogOut,
    ChatRequest,
    DisruptionRequest,
    PODecisionRequest,
    POOut,
    SKUOut,
    SupplierOut,
)
from tools.inventory_math import (
    calculate_eoq,
    calculate_reorder_point,
    calculate_safety_stock,
)
from tools.validator import validate_uploaded_dataframes
from utils.exporter import generate_csv_report, generate_pdf_report

workflow = SupplyChainWorkflow()


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Auto-initialize SQLite tables and seed demo data on startup if empty."""
    init_db()
    db = SessionLocal()
    try:
        seed_demo_data(db, force_reset=False)
    finally:
        db.close()
    yield


app = FastAPI(
    title="AI-Powered Inventory & Supply Chain Management Assistant",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["System"])
def root() -> Dict[str, str]:
    return {"service": "ChainPulse AI Supply Chain Backend", "status": "running", "health": "/api/health"}


@app.get("/api/health", tags=["System"])
def health(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Return live backend health, Groq LLM status, and table counts."""
    return {
        "status": "healthy",
        "groq_connected": config.has_valid_groq_key(),
        "groq_model": config.GROQ_MODEL,
        "hitl_threshold": config.HITL_THRESHOLD,
        "sku_count": db.query(SKU).count(),
        "supplier_count": db.query(Supplier).count(),
        "pending_orders": db.query(PurchaseOrder).filter(PurchaseOrder.status == "PENDING_APPROVAL").count(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/api/data/load-demo", tags=["Data"])
def load_demo_data(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Reset and reload deterministic 50-SKU, 12,000-sales, 10-supplier demo dataset."""
    counts = seed_demo_data(db, force_reset=True)
    return {"status": "loaded", "counts": counts}


@app.post("/api/data/upload", tags=["Data"])
async def upload_csv_datasets(
    inventory_file: Optional[UploadFile] = File(None),
    sales_file: Optional[UploadFile] = File(None),
    suppliers_file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Validate and ingest uploaded CSV files (inventory_data.csv, sales_history.csv, suppliers.csv)."""
    inv_df = None
    sales_df = None
    sup_df = None

    try:
        if inventory_file is not None:
            inv_df = pd.read_csv(io.BytesIO(await inventory_file.read()))
        if sales_file is not None:
            sales_df = pd.read_csv(io.BytesIO(await sales_file.read()))
        if suppliers_file is not None:
            sup_df = pd.read_csv(io.BytesIO(await suppliers_file.read()))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse CSV file: {exc}")

    report = validate_uploaded_dataframes(inv_df, sales_df, sup_df)
    if not report["valid"]:
        return {"validation": report, "ingested": False}

    if sup_df is not None:
        for _, row in sup_df.iterrows():
            existing = db.query(Supplier).filter(Supplier.supplier_id == str(row["supplier_id"])).first()
            payload = dict(
                supplier_id=str(row["supplier_id"]),
                name=str(row["name"]),
                category=str(row["category"]),
                unit_price=float(row["unit_price"]),
                lead_time=int(row["lead_time"]),
                moq=int(row["moq"]),
                reliability_score=float(row["reliability_score"]),
            )
            if existing:
                for k, v in payload.items():
                    setattr(existing, k, v)
            else:
                db.add(Supplier(**payload))

    if inv_df is not None:
        for _, row in inv_df.iterrows():
            sku_id = str(row["sku_id"])
            existing = db.query(SKU).filter(SKU.sku_id == sku_id).first()
            on_hand = int(row["on_hand_stock"])
            lt = int(row["lead_time"])
            hc = float(row["holding_cost"])
            mu_d = float(row.get("mu_d", 12.0)) if not pd.isna(row.get("mu_d")) else 12.0
            sigma_d = float(row.get("sigma_d", 3.0)) if not pd.isna(row.get("sigma_d")) else 3.0
            ss = calculate_safety_stock(sigma_d, lt, z=config.DEFAULT_Z)
            rop = calculate_reorder_point(mu_d, lt, ss)
            eoq = calculate_eoq(mu_d * 365.0, 55.0, hc)
            status = "CRITICAL" if on_hand <= ss else "LOW_STOCK" if on_hand <= rop else "HEALTHY"

            payload = dict(
                sku_id=sku_id,
                name=str(row["name"]),
                category=str(row["category"]),
                on_hand_stock=on_hand,
                incoming_stock=int(row["incoming_stock"]),
                backlog=int(row["backlog"]),
                lead_time=lt,
                unit_cost=float(row["unit_cost"]),
                holding_cost=hc,
                shortage_cost=float(row["shortage_cost"]),
                mu_d=mu_d,
                sigma_d=sigma_d,
                safety_stock=ss,
                rop=rop,
                eoq=eoq,
                status=status,
            )
            if existing:
                for k, v in payload.items():
                    setattr(existing, k, v)
            else:
                db.add(SKU(**payload))

    if sales_df is not None:
        mappings = [
            {
                "sku_id": str(row["sku_id"]),
                "sale_date": str(row["sale_date"]),
                "quantity_sold": int(row["quantity_sold"]),
            }
            for _, row in sales_df.iterrows()
        ]
        db.bulk_insert_mappings(SalesHistory, mappings)

    db.add(
        AgentLog(
            agent_name="DataValidator",
            sku_id=None,
            message=f"Validated & ingested CSV upload: {report['record_counts']}",
        )
    )
    db.commit()
    return {"validation": report, "ingested": True}


@app.get("/api/inventory/status", tags=["Inventory"])
def get_inventory_status(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Return full KPI summary, SKU catalog, suppliers, category costs, and recent agent logs."""
    skus = db.query(SKU).order_by(SKU.sku_id).all()
    suppliers = db.query(Supplier).order_by(Supplier.supplier_id).all()
    logs = db.query(AgentLog).order_by(AgentLog.timestamp.desc(), AgentLog.id.desc()).limit(40).all()
    pending_pos = db.query(PurchaseOrder).filter(PurchaseOrder.status == "PENDING_APPROVAL").all()

    total_value = sum(s.on_hand_stock * s.unit_cost for s in skus)
    total_holding_cost = sum(s.on_hand_stock * s.holding_cost for s in skus)
    total_shortage_exposure = sum(s.backlog * s.shortage_cost for s in skus)
    critical_count = sum(1 for s in skus if s.status == "CRITICAL")
    low_count = sum(1 for s in skus if s.status == "LOW_STOCK")
    healthy_count = sum(1 for s in skus if s.status == "HEALTHY")

    cat_map: Dict[str, Dict[str, float]] = {}
    for s in skus:
        bucket = cat_map.setdefault(
            s.category,
            {"category": s.category, "holding_cost": 0.0, "shortage_exposure": 0.0, "inventory_value": 0.0},
        )
        bucket["holding_cost"] = round(bucket["holding_cost"] + s.on_hand_stock * s.holding_cost, 2)
        bucket["shortage_exposure"] = round(bucket["shortage_exposure"] + s.backlog * s.shortage_cost, 2)
        bucket["inventory_value"] = round(bucket["inventory_value"] + s.on_hand_stock * s.unit_cost, 2)

    return {
        "kpis": {
            "total_skus": len(skus),
            "total_inventory_value": round(total_value, 2),
            "critical_count": critical_count,
            "low_stock_count": low_count,
            "healthy_count": healthy_count,
            "pending_hitl_pos": len(pending_pos),
            "pending_po_value": round(sum(p.total_cost for p in pending_pos), 2),
            "total_holding_cost": round(total_holding_cost, 2),
            "total_shortage_exposure": round(total_shortage_exposure, 2),
            "warehouse_utilization_pct": round(
                (sum(s.on_hand_stock + s.incoming_stock for s in skus) / max(1, config.MAX_WAREHOUSE_CAPACITY)) * 100.0,
                1,
            ),
        },
        "skus": [SKUOut.model_validate(s) for s in skus],
        "suppliers": [SupplierOut.model_validate(sup) for sup in suppliers],
        "logs": [AgentLogOut.model_validate(l) for l in logs],
        "category_costs": list(cat_map.values()),
    }


@app.get("/api/skus/{sku_id}/memory", tags=["Inventory"])
def get_sku_memory(sku_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Return SKU deterministic formulas (SS, ROP, EOQ) and top-6 ChromaDB similar episodes."""
    sku = db.query(SKU).filter(SKU.sku_id == sku_id).first()
    if not sku:
        raise HTTPException(status_code=404, detail=f"SKU '{sku_id}' not found.")

    state_vec = [
        float(sku.on_hand_stock),
        float(sku.backlog),
        0.0,
        float(sku.lead_time),
        float(sku.incoming_stock),
    ]
    episodes = workflow.memory.retrieve_similar(state_vec, k=6, tau=50.0)
    return {
        "sku": SKUOut.model_validate(sku),
        "state_vector": state_vec,
        "formulas": {
            "z_score": config.DEFAULT_Z,
            "safety_stock": sku.safety_stock,
            "rop": sku.rop,
            "eoq": sku.eoq,
            "inventory_position": sku.on_hand_stock + sku.incoming_stock - sku.backlog,
        },
        "similar_episodes": episodes,
    }


@app.post("/api/agents/run-replenishment", tags=["Multi-Agent AI"])
def run_replenishment(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Execute the 4-node LangGraph multi-agent replenishment pipeline."""
    res = workflow.execute_cycle(db)
    return {
        "summary": res["summary"],
        "flagged_count": res["flagged_count"],
        "capacity_capped_count": res["capacity_capped_count"],
        "created_orders": res["created_orders"],
        "orders": [POOut.model_validate(po) for po in res["orders"]],
    }


@app.post("/api/disruptions/simulate", tags=["Simulator"])
def simulate_disruption(req: DisruptionRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Inject supplier lead-time delay + demand surge and run multi-agent rerouting cycle."""
    res = workflow.execute_cycle(db, disruption_context=req.model_dump())
    return {
        "scenario": req.model_dump(),
        "summary": res["summary"],
        "flagged_count": res["flagged_count"],
        "created_orders": res["created_orders"],
        "orders": [POOut.model_validate(po) for po in res["orders"]],
    }


@app.get("/api/orders", response_model=List[POOut], tags=["HITL Procurement"])
def list_orders(status: Optional[str] = Query(None), db: Session = Depends(get_db)) -> List[POOut]:
    """List Purchase Orders with optional status filter."""
    query = db.query(PurchaseOrder)
    if status and status != "ALL":
        if status == "APPROVED_GROUP":
            query = query.filter(PurchaseOrder.status.in_(["APPROVED", "AUTO_APPROVED"]))
        else:
            query = query.filter(PurchaseOrder.status == status)
    orders = query.order_by(PurchaseOrder.created_at.desc()).all()
    return [POOut.model_validate(po) for po in orders]


@app.post("/api/orders/{po_id}/decision", response_model=POOut, tags=["HITL Procurement"])
def decide_order(po_id: str, payload: PODecisionRequest, db: Session = Depends(get_db)) -> POOut:
    """Approve or Reject a pending HITL Purchase Order with optional manager feedback."""
    po = db.query(PurchaseOrder).filter(PurchaseOrder.po_id == po_id).first()
    if not po:
        raise HTTPException(status_code=404, detail=f"PO '{po_id}' not found.")
    if po.status != "PENDING_APPROVAL":
        raise HTTPException(status_code=400, detail=f"PO '{po_id}' is already {po.status}.")

    po.status = "APPROVED" if payload.decision == "APPROVE" else "REJECTED"
    po.manager_feedback = payload.manager_feedback

    if po.status == "APPROVED":
        sku = db.query(SKU).filter(SKU.sku_id == po.sku_id).first()
        if sku:
            sku.incoming_stock += po.quantity

    db.add(
        AgentLog(
            agent_name="HITLGatekeeper",
            sku_id=po.sku_id,
            message=(
                f"Manager {po.status} {po.po_id} ({po.quantity}u, ${po.total_cost:,.2f}). "
                f"{f'Feedback: {payload.manager_feedback}' if payload.manager_feedback else ''}"
            ).strip(),
        )
    )
    db.commit()
    db.refresh(po)
    return POOut.model_validate(po)


@app.post("/api/simulation/benchmark", tags=["Simulator"])
def benchmark_simulation(
    periods: int = Query(30, ge=12, le=30),
    demand_surge_pct: float = Query(25.0, ge=-30.0, le=200.0),
    lead_time_shock: int = Query(0, ge=0, le=20),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Run 12-period or 30-day comparative Agentic AI vs Static ROP Baseline simulation."""
    return run_benchmark_simulation(
        db=db,
        periods=periods,
        demand_surge_pct=demand_surge_pct,
        lead_time_shock=lead_time_shock,
    )


@app.post("/api/chat", tags=["AI Copilot"])
def copilot_chat(payload: ChatRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Groq-powered supply chain copilot grounded in live SQLite SKUs, POs, and AgentLogs."""
    return answer_copilot_query(db, payload.message)


@app.get("/api/reports/export", tags=["Reports"])
def export_report(
    format: str = Query("csv", pattern="^(csv|pdf)$"),
    db: Session = Depends(get_db),
):
    """Export KPI summary, PO history, SKU forecasts, and CoT logs as CSV or PDF."""
    if format == "pdf":
        pdf_bytes = generate_pdf_report(db)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": "attachment; filename=supply_chain_report.pdf"},
        )

    csv_text = generate_csv_report(db)
    return StreamingResponse(
        io.StringIO(csv_text),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=supply_chain_report.csv"},
    )
