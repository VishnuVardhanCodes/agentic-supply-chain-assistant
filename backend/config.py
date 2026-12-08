"""Centralized application configuration loaded from backend/.env."""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

load_dotenv(BASE_DIR / ".env")

GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip()
HITL_THRESHOLD: float = float(os.getenv("HITL_THRESHOLD", "1000.0"))

DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./supply_chain.db").strip()
CHROMA_PERSIST_DIR: str = os.getenv("CHROMA_PERSIST_DIR", "./chroma_inventory_db").strip()

# MARLIM cost weights & inventory optimization constants
ALPHA_O: float = float(os.getenv("ALPHA_O", "0.25"))
ALPHA_H: float = float(os.getenv("ALPHA_H", "0.25"))
ALPHA_S: float = float(os.getenv("ALPHA_S", "0.50"))
DEFAULT_Z: float = float(os.getenv("DEFAULT_Z", "1.65"))
MAX_WAREHOUSE_CAPACITY: int = int(os.getenv("MAX_WAREHOUSE_CAPACITY", "5000"))


def resolve_database_url() -> str:
    """Resolve relative SQLite URLs consistently whether launched from root or backend/."""
    if DATABASE_URL.startswith("sqlite:///./"):
        rel = DATABASE_URL.replace("sqlite:///./", "", 1)
        return f"sqlite:///{(BASE_DIR / rel).as_posix()}"
    return DATABASE_URL


def resolve_chroma_dir() -> str:
    """Resolve Chroma persistence path consistently whether launched from root or backend/."""
    p = Path(CHROMA_PERSIST_DIR)
    if not p.is_absolute():
        return str((BASE_DIR / p).resolve())
    return str(p)


def has_valid_groq_key() -> bool:
    """Return True if a usable GROQ_API_KEY is configured."""
    return bool(GROQ_API_KEY) and not GROQ_API_KEY.startswith("gsk_your") and GROQ_API_KEY != "your-groq-api-key"
