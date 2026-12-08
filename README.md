# AI-Powered Inventory and Supply Chain Management Assistant

Production-ready full-stack SaaS application combining **FastAPI**, **LangGraph Multi-Agent Orchestration**, **Holt-Winters Seasonal Demand Forecasting**, **Deterministic Inventory Optimization Math** (Safety Stock, Reorder Point, EOQ, ABC Classification), **Human-in-the-Loop (HITL) Purchase Order Governance**, a **What-If Digital Twin Simulator**, and a **React + Tailwind + Recharts** executive UI.

## Architecture

- **Backend (`backend/`)**:
  - `main.py`: FastAPI REST API with CORS, CSV upload/export, HITL governance endpoints, multi-agent trigger, simulator, and grounded Copilot chat.
  - `agents/graph.py`: 4-node LangGraph `StateGraph` (`DataAuditorAgent` -> `DemandForecasterAgent` -> `InventoryOptimizerAgent` -> `ProcurementStrategistAgent`) + grounded `SupplyChainCopilot`.
  - `tools/`: Data quality validator & stockout-imputation, Holt-Winters damped-trend + 7-day seasonal forecaster, probabilistic inventory math engine, and persistent vector memory store.
  - `database.py` & `data_generator.py`: SQLite/SQLAlchemy ORM with 5 global suppliers, 16 enterprise SKUs, and 90 days of daily sales history seeded automatically on startup.
- **Frontend (`frontend/`)**:
  - React 18 + Vite + Tailwind CSS + Recharts + Lucide Icons across 5 views: Control Tower Dashboard, HITL PO Queue, What-If Simulator, SKUs & Suppliers Master, and AI Copilot Chat, plus a slide-over `SKUDetailDrawer`.

## Quick Start

### 1. Backend
```bash
cd backend
cp .env.example .env
pip install -r ../requirements.txt
uvicorn main:app --reload --port 8000
```

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.
