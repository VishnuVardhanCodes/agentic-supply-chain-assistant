"""ChromaDB-backed persistent 5D state vector memory for MARLIM/InvAgent retrieval."""

import math
import random
from typing import Any, Dict, List, Sequence

import chromadb

import config


class InventoryVectorMemory:
    """Stores 5D numeric state vectors [on_hand, backlog, upstream_backlog, lead_time, incoming]."""

    COLLECTION_NAME = "inventory_state_episodes"

    def __init__(self, persist_dir: str | None = None) -> None:
        self.persist_dir = persist_dir or config.resolve_chroma_dir()
        self.client = chromadb.PersistentClient(path=self.persist_dir)
        self.collection = self.client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            metadata={"hnsw:space": "l2"},
        )
        self.seed_baseline_episodes_if_empty()

    @staticmethod
    def _normalize_vec(state_vec: Sequence[float]) -> List[float]:
        vec = [float(x) for x in state_vec[:5]]
        while len(vec) < 5:
            vec.append(0.0)
        return vec

    def add_episode(
        self,
        episode_id: str,
        state_vec: Sequence[float],
        action: int,
        reward: float,
        rationale: str,
        sku_id: str = "GENERIC",
    ) -> None:
        """Persist a single 5D inventory state episode into ChromaDB."""
        vec = self._normalize_vec(state_vec)
        self.collection.upsert(
            ids=[episode_id],
            embeddings=[vec],
            documents=[rationale],
            metadatas=[
                {
                    "sku_id": sku_id,
                    "action": int(action),
                    "reward": round(float(reward), 2),
                    "rationale": rationale,
                    "on_hand": vec[0],
                    "backlog": vec[1],
                    "upstream_backlog": vec[2],
                    "lead_time": vec[3],
                    "incoming": vec[4],
                }
            ],
        )

    def seed_baseline_episodes_if_empty(self) -> None:
        """Auto-seed 100 baseline historical inventory episodes when collection is empty."""
        if self.collection.count() > 0:
            return

        rng = random.Random(2026)
        ids: List[str] = []
        embeddings: List[List[float]] = []
        documents: List[str] = []
        metadatas: List[Dict[str, Any]] = []

        for idx in range(1, 101):
            on_hand = float(rng.randint(0, 180))
            backlog = float(rng.randint(0, 35) if on_hand < 45 else 0)
            upstream_backlog = float(rng.randint(0, 25))
            lead_time = float(rng.randint(2, 14))
            incoming = float(rng.randint(0, 80))

            # Optimal heuristic action based on state
            target_level = 45.0 + lead_time * 12.0 + backlog * 1.4
            action = max(0, int(round(max(0.0, target_level - on_hand - incoming))))
            # Simulated negative MARLIM cost as reward
            est_holding = max(0.0, on_hand + action - 40.0) * 1.5
            est_shortage = max(0.0, backlog - on_hand) * 14.0
            reward = -round(0.25 * (25.0 if action > 0 else 0.0) + 0.25 * est_holding + 0.50 * est_shortage, 2)

            rationale = (
                f"Historical episode #{idx}: on_hand={int(on_hand)}, backlog={int(backlog)}, "
                f"LT={int(lead_time)}d, incoming={int(incoming)} -> ordered {action}u (reward={reward})."
            )

            ids.append(f"ep_{idx:03d}")
            embeddings.append([on_hand, backlog, upstream_backlog, lead_time, incoming])
            documents.append(rationale)
            metadatas.append(
                {
                    "sku_id": f"HIST-{(idx % 50) + 1:03d}",
                    "action": action,
                    "reward": reward,
                    "rationale": rationale,
                    "on_hand": on_hand,
                    "backlog": backlog,
                    "upstream_backlog": upstream_backlog,
                    "lead_time": lead_time,
                    "incoming": incoming,
                }
            )

        self.collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )

    def retrieve_similar(
        self,
        state_vec: Sequence[float],
        k: int = 6,
        tau: float = 50.0,
    ) -> List[Dict[str, Any]]:
        """
        Retrieve top-k nearest neighbor episodes sorted by Euclidean distance.
        Computes similarity weight exp(-distance / tau) for MARLIM policy guidance.
        """
        count = self.collection.count()
        if count == 0:
            return []

        vec = self._normalize_vec(state_vec)
        n_results = min(max(1, k), count)
        res = self.collection.query(
            query_embeddings=[vec],
            n_results=n_results,
            include=["metadatas", "documents", "distances"],
        )

        ids_list = (res.get("ids") or [[]])[0]
        dists = (res.get("distances") or [[]])[0]
        metas = (res.get("metadatas") or [[]])[0]
        docs = (res.get("documents") or [[]])[0]

        episodes: List[Dict[str, Any]] = []
        for ep_id, sq_dist, meta, doc in zip(ids_list, dists, metas, docs):
            # Chroma l2 returns squared L2 distance; take sqrt for true Euclidean distance
            euclid_dist = round(math.sqrt(max(0.0, float(sq_dist))), 3)
            weight = round(math.exp(-euclid_dist / max(1e-6, float(tau))), 4)
            episodes.append(
                {
                    "episode_id": ep_id,
                    "distance": euclid_dist,
                    "similarity_weight": weight,
                    "within_tau": euclid_dist <= tau,
                    "sku_id": meta.get("sku_id", "HIST"),
                    "action": int(meta.get("action", 0)),
                    "reward": float(meta.get("reward", 0.0)),
                    "rationale": meta.get("rationale") or doc,
                    "state_vector": [
                        float(meta.get("on_hand", 0.0)),
                        float(meta.get("backlog", 0.0)),
                        float(meta.get("upstream_backlog", 0.0)),
                        float(meta.get("lead_time", 1.0)),
                        float(meta.get("incoming", 0.0)),
                    ],
                }
            )

        episodes.sort(key=lambda item: item["distance"])
        return episodes
