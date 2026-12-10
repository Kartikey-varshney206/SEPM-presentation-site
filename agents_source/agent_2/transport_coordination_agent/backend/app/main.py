"""Layer 8: FastAPI Server with SSE Streaming, HITL Approval, Observability & Evals."""

import json
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sse_starlette.sse import EventSourceResponse

from .agent_graph import run_coordination_pipeline, stream_coordination_pipeline
from .config import settings
from .evals import run_eval_suite
from .mcp_server import A2A_AGENT_CARDS
from .rag import store
from .schemas import CoordinateRequest, CoordinationPlan, DispatcherDecisionRequest


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await store.ensure_seeded()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": settings.app_name,
        "nvidia_nim_configured": bool(settings.nvidia_api_key),
        "google_maps_configured": bool(settings.google_maps_api_key),
        "brain_model": settings.brain_model,
        "worker_model": settings.worker_model,
        "embed_model": settings.embed_model,
        "chroma_docs": store.collection.count(),
        "optional_adapters": {
            "tavily": bool(settings.tavily_api_key),
            "langfuse": bool(settings.langfuse_public_key and settings.langfuse_secret_key),
            "redis": bool(settings.redis_url),
            "e2b": bool(settings.e2b_api_key),
        },
    }


@app.get("/api/a2a/agents")
async def get_a2a_agents() -> dict[str, Any]:
    return {"agents": [card.model_dump() for card in A2A_AGENT_CARDS]}


@app.post("/api/coordinate", response_model=CoordinationPlan)
async def coordinate(request: CoordinateRequest) -> CoordinationPlan:
    return await run_coordination_pipeline(request)


@app.post("/api/coordinate/stream")
async def coordinate_stream(request: CoordinateRequest) -> EventSourceResponse:
    async def event_generator():
        async for ev in stream_coordination_pipeline(request):
            yield {
                "event": ev["event"],
                "data": json.dumps(ev["data"]),
            }

    return EventSourceResponse(event_generator())


@app.post("/api/dispatch/{run_id}/decision")
async def dispatcher_decision(run_id: str, body: DispatcherDecisionRequest) -> dict[str, Any]:
    updated = store.update_dispatcher_decision(
        run_id=run_id,
        decision=body.decision,
        decided_by=body.decided_by,
        note=body.note,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Run or dispatcher recommendation not found.")
    return {"status": "updated", "recommendation": updated}


@app.get("/api/observability/metrics")
async def observability_metrics() -> dict[str, Any]:
    return store.get_observability_metrics()


@app.post("/api/evals/run")
async def run_evals() -> dict[str, Any]:
    return await run_eval_suite()
