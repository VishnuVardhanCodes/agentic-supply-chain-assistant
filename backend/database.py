"""SQLAlchemy ORM models and database session management."""

from datetime import datetime, timezone
from typing import Generator

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Session, relationship, sessionmaker

from config import get_settings

settings = get_settings()

connect_args = {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(settings.DATABASE_URL, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


class Base(DeclarativeBase):
    """Base declarative class for ORM models."""


def utc_now() -> datetime:
    """Return timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


class Supplier(Base):
    """Supplier master data with lead-time and reliability metrics."""

    __tablename__ = "suppliers"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(32), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    region = Column(String(80), nullable=False)
    contact_email = Column(String(120), nullable=False)
    avg_lead_time_days = Column(Float, nullable=False, default=7.0)
    lead_time_std_days = Column(Float, nullable=False, default=1.5)
    reliability_score = Column(Float, nullable=False, default=0.94)
    on_time_rate = Column(Float, nullable=False, default=0.92)
    payment_terms = Column(String(40), nullable=False, default="Net 30")
    active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)

    skus = relationship("SKU", back_populates="supplier")
    purchase_orders = relationship("PurchaseOrder", back_populates="supplier")


class SKU(Base):
    """Inventory SKU master data and live stock levels."""

    __tablename__ = "skus"

    id = Column(Integer, primary_key=True, index=True)
    sku_code = Column(String(40), unique=True, nullable=False, index=True)
    name = Column(String(140), nullable=False)
    category = Column(String(60), nullable=False, index=True)
    warehouse = Column(String(60), nullable=False, default="US-East-DC")
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=False)

    current_stock = Column(Integer, nullable=False, default=0)
    in_transit_stock = Column(Integer, nullable=False, default=0)
    reserved_stock = Column(Integer, nullable=False, default=0)

    unit_cost = Column(Float, nullable=False)
    selling_price = Column(Float, nullable=False)
    holding_cost_rate = Column(Float, nullable=False, default=0.22)
    ordering_cost = Column(Float, nullable=False, default=75.0)

    lead_time_days = Column(Float, nullable=False, default=7.0)
    service_level_target = Column(Float, nullable=False, default=0.95)
    moq = Column(Integer, nullable=False, default=10)
    shelf_life_days = Column(Integer, nullable=True)

    abc_class = Column(String(4), nullable=False, default="B")
    safety_stock = Column(Integer, nullable=False, default=0)
    reorder_point = Column(Integer, nullable=False, default=0)
    eoq = Column(Integer, nullable=False, default=0)
    avg_daily_demand = Column(Float, nullable=False, default=10.0)
    demand_std_dev = Column(Float, nullable=False, default=2.5)
    days_of_supply = Column(Float, nullable=False, default=0.0)
    stock_status = Column(String(24), nullable=False, default="HEALTHY")

    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    supplier = relationship("Supplier", back_populates="skus")
    sales_history = relationship(
        "SalesRecord", back_populates="sku", cascade="all, delete-orphan"
    )
    purchase_orders = relationship(
        "PurchaseOrder", back_populates="sku", cascade="all, delete-orphan"
    )


class SalesRecord(Base):
    """Daily historical demand, stockout, and promotion records per SKU."""

    __tablename__ = "sales_records"

    id = Column(Integer, primary_key=True, index=True)
    sku_id = Column(Integer, ForeignKey("skus.id"), nullable=False, index=True)
    date = Column(String(16), nullable=False, index=True)
    units_sold = Column(Integer, nullable=False)
    promo_flag = Column(Boolean, nullable=False, default=False)
    stockout_flag = Column(Boolean, nullable=False, default=False)
    unit_price = Column(Float, nullable=False)

    sku = relationship("SKU", back_populates="sales_history")


class PurchaseOrder(Base):
    """AI-proposed or human-approved replenishment purchase orders (HITL Queue)."""

    __tablename__ = "purchase_orders"

    id = Column(Integer, primary_key=True, index=True)
    po_number = Column(String(40), unique=True, nullable=False, index=True)
    sku_id = Column(Integer, ForeignKey("skus.id"), nullable=False, index=True)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=False)

    recommended_qty = Column(Integer, nullable=False)
    approved_qty = Column(Integer, nullable=True)
    unit_cost = Column(Float, nullable=False)
    total_cost = Column(Float, nullable=False)

    status = Column(String(24), nullable=False, default="PENDING_APPROVAL", index=True)
    urgency = Column(String(20), nullable=False, default="HIGH")
    confidence_score = Column(Float, nullable=False, default=0.88)
    expected_delivery_days = Column(Float, nullable=False, default=7.0)

    ai_rationale = Column(Text, nullable=False)
    risk_flags = Column(Text, nullable=False, default="[]")
    reviewer_note = Column(Text, nullable=True)
    reviewed_by = Column(String(80), nullable=True)

    created_at = Column(DateTime(timezone=True), default=utc_now)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)

    sku = relationship("SKU", back_populates="purchase_orders")
    supplier = relationship("Supplier", back_populates="purchase_orders")


class AgentLog(Base):
    """Structured audit log of multi-agent pipeline execution steps."""

    __tablename__ = "agent_logs"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(String(64), nullable=False, index=True)
    agent_name = Column(String(64), nullable=False)
    step = Column(String(64), nullable=False)
    severity = Column(String(16), nullable=False, default="INFO")
    sku_code = Column(String(40), nullable=True)
    message = Column(Text, nullable=False)
    details_json = Column(Text, nullable=False, default="{}")
    created_at = Column(DateTime(timezone=True), default=utc_now)


class SimulationRun(Base):
    """Stored what-if supply chain disruption and demand surge simulations."""

    __tablename__ = "simulation_runs"

    id = Column(Integer, primary_key=True, index=True)
    scenario_name = Column(String(120), nullable=False)
    demand_multiplier = Column(Float, nullable=False, default=1.0)
    lead_time_delta_days = Column(Float, nullable=False, default=0.0)
    service_level_target = Column(Float, nullable=False, default=0.95)
    supplier_outage_code = Column(String(40), nullable=True)
    budget_cap = Column(Float, nullable=True)
    summary_json = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now)


def init_db() -> None:
    """Create all database tables if they do not exist."""
    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
