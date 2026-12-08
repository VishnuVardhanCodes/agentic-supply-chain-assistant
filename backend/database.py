"""SQLAlchemy ORM models, engine setup, and session dependency."""

from datetime import datetime, timezone
from typing import Generator

from sqlalchemy import Column, DateTime, Float, Integer, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

import config


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


db_url = config.resolve_database_url()
connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
engine = create_engine(db_url, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


class Base(DeclarativeBase):
    """Declarative base for all ORM entities."""


class SKU(Base):
    """Master SKU inventory state, cost parameters, and deterministic policy outputs."""

    __tablename__ = "skus"

    sku_id = Column(String(32), primary_key=True, index=True)
    name = Column(String(160), nullable=False)
    category = Column(String(64), nullable=False, index=True)
    on_hand_stock = Column(Integer, nullable=False, default=0)
    incoming_stock = Column(Integer, nullable=False, default=0)
    backlog = Column(Integer, nullable=False, default=0)
    lead_time = Column(Integer, nullable=False, default=5)
    unit_cost = Column(Float, nullable=False, default=25.0)
    holding_cost = Column(Float, nullable=False, default=2.5)
    shortage_cost = Column(Float, nullable=False, default=15.0)
    mu_d = Column(Float, nullable=False, default=10.0)
    sigma_d = Column(Float, nullable=False, default=3.0)
    safety_stock = Column(Integer, nullable=False, default=0)
    rop = Column(Integer, nullable=False, default=0)
    eoq = Column(Integer, nullable=False, default=0)
    status = Column(String(24), nullable=False, default="HEALTHY", index=True)


class SalesHistory(Base):
    """Historical daily unit sales per SKU."""

    __tablename__ = "sales_history"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    sku_id = Column(String(32), nullable=False, index=True)
    sale_date = Column(String(16), nullable=False, index=True)
    quantity_sold = Column(Integer, nullable=False, default=0)


class Supplier(Base):
    """Approved vendor catalog with pricing, MOQ, lead time, and SLA reliability."""

    __tablename__ = "suppliers"

    supplier_id = Column(String(32), primary_key=True, index=True)
    name = Column(String(140), nullable=False)
    category = Column(String(64), nullable=False, index=True)
    unit_price = Column(Float, nullable=False)
    lead_time = Column(Integer, nullable=False)
    moq = Column(Integer, nullable=False, default=10)
    reliability_score = Column(Float, nullable=False, default=0.95)


class PurchaseOrder(Base):
    """Autonomous or HITL-gated replenishment purchase order."""

    __tablename__ = "purchase_orders"

    po_id = Column(String(40), primary_key=True, index=True)
    sku_id = Column(String(32), nullable=False, index=True)
    sku_name = Column(String(160), nullable=False)
    supplier_id = Column(String(32), nullable=False)
    supplier_name = Column(String(140), nullable=False)
    runner_up_supplier = Column(String(140), nullable=False, default="N/A")
    quantity = Column(Integer, nullable=False)
    unit_cost = Column(Float, nullable=False)
    total_cost = Column(Float, nullable=False)
    expected_delivery = Column(String(32), nullable=False)
    status = Column(String(32), nullable=False, default="PENDING_APPROVAL", index=True)
    cot_rationale = Column(Text, nullable=False)
    manager_feedback = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)


class AgentLog(Base):
    """Multi-agent Chain-of-Thought execution audit trail."""

    __tablename__ = "agent_logs"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    timestamp = Column(DateTime(timezone=True), default=utc_now, index=True)
    agent_name = Column(String(64), nullable=False)
    sku_id = Column(String(32), nullable=True, index=True)
    message = Column(Text, nullable=False)


def init_db() -> None:
    """Create all SQLite tables if they do not exist."""
    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Yield a scoped SQLAlchemy session for FastAPI endpoints."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
