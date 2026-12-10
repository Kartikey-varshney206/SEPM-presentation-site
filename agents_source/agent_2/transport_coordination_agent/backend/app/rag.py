"""Layer 6: Chroma Vector RAG (NVIDIA NIM Embeddings) + SQLite State & Telemetry Store."""

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import chromadb

from .config import settings
from .gateway import nim_embed_texts

# City-wide Bengaluru multi-modal operational knowledge (general network rules & hub topology,
# NOT tied to any single forced route).
BENGALURU_TRANSIT_KNOWLEDGE: list[dict[str, str]] = [
    {
        "id": "metro-network-overview",
        "title": "Namma Metro Core Network & Interchange Architecture",
        "category": "metro",
        "content": (
            "Namma Metro (BMRCL) operates the Purple Line (Challaghatta to Whitefield/Kadugodi), "
            "Green Line (Madavara to Silk Institute), and Yellow Line (RV Road to Bommasandra/Electronic City). "
            "Key intra-metro interchanges are Nadaprabhu Kempegowda Station (Majestic, Purple-Green) and "
            "Rashtreeya Vidyalaya Road (RV Road, Green-Yellow). Peak headways are typically 4-6 minutes on "
            "Purple/Green lines and 10-15 minutes on Yellow/outer extensions; technical faults can stall "
            "sections suddenly without automated BMTC shuttle rerouting."
        ),
    },
    {
        "id": "rail-hubs-overview",
        "title": "Bengaluru Railway & Suburban Rail Transfer Hubs",
        "category": "rail",
        "content": (
            "Major Indian Railways and suburban/MEMU hubs across Bengaluru include KSR Bengaluru City "
            "(directly linked to Majestic Metro), Yesvantpur Junction (linked to Yesvantpur Green Line Metro), "
            "Krishnarajapuram / KR Puram (linked to KR Puram Purple Line Metro & ORR BMTC bays), "
            "Baiyappanahalli / Benniganahalli (Purple Line & eastern rail link), SMVT Baiyappanahalli "
            "(major terminal relying on feeder loops to Baiyappanahalli & SV Road Metro), Cantonment, "
            "Kengeri, Yelahanka, Whitefield Railway Station, and Karmelaram. Delayed mainline trains often "
            "dump 500-1500 passengers outside peak feeder bus arrival windows."
        ),
    },
    {
        "id": "bmtc-feeder-architecture",
        "title": "BMTC Feeder, Vajra & Ring Road Bus Coordination Rules",
        "category": "bus",
        "content": (
            "BMTC runs dedicated Metro Feeder (MF-series) loops around stations, Vajra AC buses (V-series), "
            "Outer Ring Road high-frequency trunks (500-series), Vayu Vajra airport coaches (KIA-series), "
            "and ordinary city routes anchored at Traffic and Transit Management Centres (TTMCs) such as "
            "Banashankari, Shantinagar, Vijayanagar, Yesvantpur, Kengeri, Domlur, Koramangala, and Whitefield. "
            "Road congestion and monsoon downpours frequently cause bus bunching and 15-35 minute schedule drift, "
            "making static timetable transfers unreliable unless feeder holds or alternate rail/metro hops are used."
        ),
    },
    {
        "id": "last-mile-gate-safety",
        "title": "Station Exit Gates, Foot-Over-Bridges & Crosswalk Safety",
        "category": "walkability",
        "content": (
            "At multi-lane arterial junctions and major Bengaluru railway/metro interchanges, exiting on the wrong "
            "side forces riders to cross un-signalized highway lanes or walk 400m+ around barricades. "
            "Commuters should prioritize exits with direct Foot-Over-Bridges (FOBs), metro concourse skywalks, "
            "or designated TTMC / BMTC bus bays on the departure side of travel. Always verify sidewalk and "
            "crossing access via OpenStreetMap topology before recommending a tight bus transfer (<6 minutes)."
        ),
    },
    {
        "id": "transfer-survival-heuristics",
        "title": "Multi-Modal Transfer Breakage & Dispatcher Hold Policy",
        "category": "coordination",
        "content": (
            "When transferring from Train to Metro or Metro to BMTC Feeder, a connection buffer under 5 minutes "
            "during peak Bengaluru hours (08:30-11:00 and 17:30-21:00) or rain carries high breakage risk due to "
            "security screening queues, tap-out congestion, and irregular bus arrivals. Holding an outgoing BMTC "
            "feeder bus by 2-4 minutes at a hub can rescue dozens of arriving rail/metro riders when downstream "
            "headway slack exists, subject to explicit human dispatcher approval."
        ),
    },
    {
        "id": "disruption-contingency-playbook",
        "title": "Contingency Relay Playbook During Metro Faults or Rain Gridlock",
        "category": "disruption",
        "content": (
            "During Namma Metro power/signal disruptions or severe waterlogging on arterial roads, the optimal "
            "recovery uses hybrid relays: (1) bypass gridlocked ring roads via suburban/MEMU trains between "
            "KSR, Cantonment, Baiyappanahalli, KR Puram, Whitefield, Yesvantpur, or Yelahanka; (2) pivot to "
            "parallel BMTC trunk services from the nearest TTMC; or (3) dispatch short-turn shuttle buses "
            "between stalled metro stations after dispatcher sign-off."
        ),
    },
]


def _deterministic_fallback_embed(texts: list[str], dim: int = 2048) -> list[list[float]]:
    """Fallback deterministic normalized vector if NIM embedding endpoint is temporarily unreachable."""
    vectors: list[list[float]] = []
    for text in texts:
        vec = [0.0] * dim
        for token in text.lower().split():
            h = int(hashlib.sha256(token.encode("utf-8")).hexdigest(), 16)
            idx = h % dim
            vec[idx] += 1.0
        norm = sum(v * v for v in vec) ** 0.5 or 1.0
        vectors.append([v / norm for v in vec])
    return vectors


class TransitKnowledgeAndState:
    """Manages Chroma vector RAG and SQLite state/observability."""

    def __init__(self) -> None:
        self.db_path = Path(settings.sqlite_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_sqlite()

        Path(settings.chroma_path).mkdir(parents=True, exist_ok=True)
        self.chroma_client = chromadb.PersistentClient(path=settings.chroma_path)
        self.collection = self.chroma_client.get_or_create_collection(
            name="bengaluru_transit_memory",
            metadata={"hnsw:space": "cosine"},
        )
        self._seeded = self.collection.count() >= len(BENGALURU_TRANSIT_KNOWLEDGE)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_sqlite(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS coordination_runs (
                    run_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    role TEXT NOT NULL,
                    prompt TEXT NOT NULL,
                    origin_name TEXT NOT NULL,
                    destination_name TEXT NOT NULL,
                    survival_score INTEGER NOT NULL,
                    risk_band TEXT NOT NULL,
                    auto_pivot INTEGER NOT NULL,
                    total_latency_ms INTEGER NOT NULL,
                    total_tokens INTEGER NOT NULL,
                    brain_model TEXT NOT NULL,
                    guardrail_allowed INTEGER NOT NULL,
                    plan_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS dispatcher_decisions (
                    recommendation_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    action_type TEXT NOT NULL,
                    approval_status TEXT NOT NULL,
                    decided_by TEXT,
                    decision_note TEXT,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS session_memory (
                    session_id TEXT PRIMARY KEY,
                    last_origin TEXT,
                    last_destination TEXT,
                    preferred_language TEXT DEFAULT 'en',
                    updated_at TEXT NOT NULL
                );
                """
            )

    async def ensure_seeded(self) -> None:
        """Seed Chroma with Bengaluru multi-modal transit operational knowledge using NIM embeddings."""
        if self._seeded and self.collection.count() >= len(BENGALURU_TRANSIT_KNOWLEDGE):
            return
        ids = [doc["id"] for doc in BENGALURU_TRANSIT_KNOWLEDGE]
        docs = [f"{doc['title']}: {doc['content']}" for doc in BENGALURU_TRANSIT_KNOWLEDGE]
        metas = [{"title": doc["title"], "category": doc["category"]} for doc in BENGALURU_TRANSIT_KNOWLEDGE]
        try:
            embeddings = await nim_embed_texts(docs, input_type="passage")
        except Exception:
            embeddings = _deterministic_fallback_embed(docs)
        self.collection.upsert(ids=ids, documents=docs, metadatas=metas, embeddings=embeddings)
        self._seeded = True

    async def search_knowledge(self, query: str, top_k: int = 3) -> list[dict[str, str]]:
        """Retrieve relevant Bengaluru transit coordination knowledge from Chroma."""
        await self.ensure_seeded()
        try:
            q_emb = await nim_embed_texts([query], input_type="query")
        except Exception:
            q_emb = _deterministic_fallback_embed([query])
        results = self.collection.query(query_embeddings=q_emb, n_results=min(top_k, self.collection.count()))
        hits: list[dict[str, str]] = []
        docs = (results.get("documents") or [[]])[0]
        metas = (results.get("metadatas") or [[]])[0]
        for doc, meta in zip(docs, metas):
            hits.append({"title": (meta or {}).get("title", "Transit Memory"), "content": doc})
        return hits

    def save_run(self, plan_dict: dict[str, Any], prompt: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO coordination_runs (
                    run_id, session_id, created_at, role, prompt,
                    origin_name, destination_name, survival_score, risk_band,
                    auto_pivot, total_latency_ms, total_tokens, brain_model,
                    guardrail_allowed, plan_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    plan_dict["run_id"],
                    plan_dict["session_id"],
                    now,
                    plan_dict["role"],
                    prompt,
                    plan_dict["origin"]["name"],
                    plan_dict["destination"]["name"],
                    plan_dict["transfer_survival_score"],
                    plan_dict["risk_band"],
                    1 if plan_dict.get("auto_pivot_triggered") else 0,
                    plan_dict.get("total_latency_ms", 0),
                    plan_dict.get("total_tokens", 0),
                    plan_dict.get("brain_model_used", ""),
                    1 if plan_dict.get("guardrail_report", {}).get("allowed", True) else 0,
                    json.dumps(plan_dict),
                ),
            )
            rec = plan_dict.get("dispatcher_recommendation")
            if rec:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO dispatcher_decisions (
                        recommendation_id, run_id, action_type, approval_status,
                        decided_by, decision_note, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        rec["recommendation_id"],
                        plan_dict["run_id"],
                        rec["action_type"],
                        rec["approval_status"],
                        rec.get("decided_by"),
                        rec.get("decision_note"),
                        now,
                    ),
                )
            conn.execute(
                """
                INSERT OR REPLACE INTO session_memory (
                    session_id, last_origin, last_destination, preferred_language, updated_at
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    plan_dict["session_id"],
                    plan_dict["origin"]["name"],
                    plan_dict["destination"]["name"],
                    plan_dict.get("target_language", "en"),
                    now,
                ),
            )

    def update_dispatcher_decision(
        self,
        run_id: str,
        decision: str,
        decided_by: str,
        note: str,
    ) -> dict[str, Any] | None:
        now = datetime.now(timezone.utc).isoformat()
        new_status = "APPROVED" if decision == "APPROVE" else "REJECTED"
        with self._connect() as conn:
            row = conn.execute(
                "SELECT plan_json FROM coordination_runs WHERE run_id = ?", (run_id,)
            ).fetchone()
            if not row:
                return None
            plan = json.loads(row["plan_json"])
            rec = plan.get("dispatcher_recommendation")
            if not rec:
                return None
            rec["approval_status"] = new_status
            rec["decided_by"] = decided_by
            rec["decision_note"] = note or f"Dispatcher {new_status.lower()} action at {now}."
            plan["dispatcher_recommendation"] = rec
            conn.execute(
                "UPDATE coordination_runs SET plan_json = ? WHERE run_id = ?",
                (json.dumps(plan), run_id),
            )
            conn.execute(
                """
                UPDATE dispatcher_decisions
                SET approval_status = ?, decided_by = ?, decision_note = ?, updated_at = ?
                WHERE run_id = ?
                """,
                (new_status, decided_by, rec["decision_note"], now, run_id),
            )
            return rec

    def get_session_memory(self, session_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM session_memory WHERE session_id = ?", (session_id,)
            ).fetchone()
            return dict(row) if row else None

    def get_observability_metrics(self) -> dict[str, Any]:
        with self._connect() as conn:
            agg = conn.execute(
                """
                SELECT
                    COUNT(*) as total_runs,
                    COALESCE(AVG(total_latency_ms), 0) as avg_latency_ms,
                    COALESCE(SUM(total_tokens), 0) as total_tokens,
                    COALESCE(AVG(survival_score), 0) as avg_survival_score,
                    COALESCE(SUM(auto_pivot), 0) as total_pivots,
                    COALESCE(SUM(CASE WHEN guardrail_allowed = 0 THEN 1 ELSE 0 END), 0) as guardrail_blocks
                FROM coordination_runs
                """
            ).fetchone()
            dec = conn.execute(
                """
                SELECT
                    SUM(CASE WHEN approval_status = 'APPROVED' THEN 1 ELSE 0 END) as approved,
                    SUM(CASE WHEN approval_status = 'REJECTED' THEN 1 ELSE 0 END) as rejected,
                    SUM(CASE WHEN approval_status = 'PENDING' THEN 1 ELSE 0 END) as pending
                FROM dispatcher_decisions
                """
            ).fetchone()
            recent_rows = conn.execute(
                """
                SELECT run_id, created_at, role, origin_name, destination_name,
                       survival_score, risk_band, auto_pivot, total_latency_ms,
                       total_tokens, brain_model
                FROM coordination_runs
                ORDER BY created_at DESC LIMIT 8
                """
            ).fetchall()

        return {
            "total_runs": agg["total_runs"] or 0,
            "avg_latency_ms": round(agg["avg_latency_ms"] or 0, 1),
            "total_tokens": agg["total_tokens"] or 0,
            "avg_survival_score": round(agg["avg_survival_score"] or 0, 1),
            "total_pivots": agg["total_pivots"] or 0,
            "guardrail_blocks": agg["guardrail_blocks"] or 0,
            "dispatcher_decisions": {
                "approved": (dec["approved"] or 0) if dec else 0,
                "rejected": (dec["rejected"] or 0) if dec else 0,
                "pending": (dec["pending"] or 0) if dec else 0,
            },
            "chroma_knowledge_docs": self.collection.count(),
            "recent_runs": [dict(r) for r in recent_rows],
        }


store = TransitKnowledgeAndState()
