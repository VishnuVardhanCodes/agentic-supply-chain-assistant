"""Persistent semantic vector memory for supply chain incidents, PO rationales, and notes."""

import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

from config import get_settings


class SupplyChainVectorMemory:
    """Zero-dependency persistent vector store using hashed n-gram embeddings + cosine similarity."""

    DIM = 256

    def __init__(self, store_path: str | None = None) -> None:
        settings = get_settings()
        self.path = Path(store_path or settings.VECTOR_MEMORY_PATH)
        self.records: List[Dict[str, Any]] = []
        self._load()

    def _load(self) -> None:
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    self.records = data
            except (json.JSONDecodeError, OSError):
                self.records = []

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.records, indent=2), encoding="utf-8")

    @classmethod
    def _embed(cls, text: str) -> List[float]:
        """Create a deterministic normalized feature vector from word + char trigrams."""
        vec = np.zeros(cls.DIM, dtype=float)
        tokens = re.findall(r"[a-z0-9_-]+", text.lower())
        features: List[str] = []
        for tok in tokens:
            features.append(tok)
            if len(tok) >= 3:
                for i in range(len(tok) - 2):
                    features.append(tok[i : i + 3])

        for feat in features:
            idx = hash(feat) % cls.DIM
            vec[idx] += 1.0

        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec /= norm
        return [round(float(x), 5) for x in vec]

    @staticmethod
    def _cosine(a: List[float], b: List[float]) -> float:
        dot = sum(x * y for x, y in zip(a, b))
        na = math.sqrt(sum(x * x for x in a))
        nb = math.sqrt(sum(y * y for y in b))
        if na == 0 or nb == 0:
            return 0.0
        return dot / (na * nb)

    def add_memory(
        self,
        text: str,
        category: str = "decision",
        sku_code: str | None = None,
        metadata: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        """Store a new supply chain memory entry with its embedding."""
        entry = {
            "id": f"mem_{len(self.records) + 1}_{int(datetime.now(timezone.utc).timestamp())}",
            "text": text,
            "category": category,
            "sku_code": sku_code,
            "metadata": metadata or {},
            "created_at": datetime.now(timezone.utc).isoformat(),
            "embedding": self._embed(text),
        }
        self.records.append(entry)
        # Keep store bounded to latest 500 entries for fast lookup
        if len(self.records) > 500:
            self.records = self.records[-500:]
        self._save()
        return {k: v for k, v in entry.items() if k != "embedding"}

    def search(self, query: str, top_k: int = 4, sku_code: str | None = None) -> List[Dict[str, Any]]:
        """Retrieve top-k semantically relevant past supply chain memories."""
        if not self.records:
            return []

        q_vec = self._embed(query)
        scored: List[tuple[float, Dict[str, Any]]] = []
        query_lower = query.lower()

        for rec in self.records:
            sim = self._cosine(q_vec, rec.get("embedding", []))
            if sku_code and rec.get("sku_code") == sku_code:
                sim += 0.25
            elif rec.get("sku_code") and rec["sku_code"].lower() in query_lower:
                sim += 0.25
            scored.append((sim, rec))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        results: List[Dict[str, Any]] = []
        for score, rec in scored[:top_k]:
            if score <= 0.05 and len(results) > 0:
                continue
            results.append(
                {
                    "id": rec["id"],
                    "text": rec["text"],
                    "category": rec["category"],
                    "sku_code": rec.get("sku_code"),
                    "score": round(float(score), 3),
                    "created_at": rec["created_at"],
                }
            )
        return results

    def seed_defaults_if_empty(self) -> None:
        """Populate baseline operational memories if the store is currently empty."""
        if self.records:
            return
        defaults = [
            (
                "Q4 holiday surge historically raises Consumer Electronics and Smart Home demand by 35-45% across US-East-DC.",
                "seasonal_insight",
                None,
            ),
            (
                "Shenzhen Apex Components experiences 4-7 day customs clearance delays during typhoon season and Lunar New Year.",
                "supplier_risk",
                "SKU-EL-101",
            ),
            (
                "Perishable Cold-Chain consumables require capping replenishment orders at 75% of shelf-life demand to prevent spoilage write-offs.",
                "policy_rule",
                "SKU-CC-401",
            ),
            (
                "High-value purchase orders above $5,000 require explicit Human-in-the-Loop (HITL) sign-off before ERP release.",
                "governance",
                None,
            ),
        ]
        for text, cat, sku in defaults:
            self.add_memory(text=text, category=cat, sku_code=sku)
