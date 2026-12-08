# AI-Powered Inventory and Supply Chain Management Assistant

Production-ready full-stack SaaS application featuring **FastAPI**, **LangGraph 4-Agent Orchestration** (`monitor_ima` → `forecast_dfa` → `optimize_roa` → `procure_spa`), **Groq `llama-3.3-70b-versatile`** with deterministic safety-stock fallback, **ChromaDB 5D Vector Memory**, **MARLIM Capacity & Cost Optimization**, **Human-in-the-Loop (HITL) Governance**, **Disruption & Benchmark Simulation**, and a **Poppins B2B SaaS React + Tailwind + Recharts** interface.

## Launch Commands

### Terminal 1 — Backend
```bash
cd backend
uvicorn main:app --reload --port 8000
```

### Terminal 2 — Frontend
```bash
cd frontend
npm run dev
```
Open `http://localhost:5173`.
