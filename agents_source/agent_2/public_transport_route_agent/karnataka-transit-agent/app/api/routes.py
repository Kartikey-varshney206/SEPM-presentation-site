from typing import Any, Dict, List
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from app.models.task import TaskCreateRequest, TaskState, ApprovalDecision
from app.models.tool import ToolDefinition
from app.core.agent import task_agent
from app.storage.task_store import task_store
from app.storage.transit_db import transit_db, find_bangalore_journeys
from app.tools.registry import tool_registry
from app.config import settings

api_router = APIRouter(prefix="/api", tags=["Public Transport Route Optimization Agent"])


class TransitIngestRequest(BaseModel):
    name: str = Field(..., description="Unique dataset identifier")
    data: Dict[str, Any] = Field(..., description="Transit network JSON")


@api_router.get("/health")
def health_check():
    return {
        "status": "healthy",
        "agent": "Public Transport Route Optimization Agent",
        "provider": settings.LLM_PROVIDER,
        "tools_registered": len(tool_registry.list_tools()),
        "strict_approval_mode": settings.STRICT_APPROVAL_MODE,
        "transit_network": transit_db.get_network_summary(),
    }


@api_router.get("/tools", response_model=List[ToolDefinition])
def list_available_tools():
    return tool_registry.list_tools()


@api_router.post("/tasks", response_model=TaskState)
async def create_and_execute_task(request: TaskCreateRequest):
    if not request.goal.strip():
        raise HTTPException(status_code=400, detail="Goal cannot be empty.")
    return await task_agent.create_and_start_task(
        goal=request.goal,
        constraints=request.explicit_constraints,
        auto_execute=request.auto_execute,
        pre_authorized_actions=request.pre_authorized_actions,
        custom_provider=request.llm_provider,
        custom_api_key=request.llm_api_key,
    )


@api_router.get("/tasks", response_model=List[TaskState])
def list_tasks():
    return task_store.list()


@api_router.get("/tasks/{task_id}", response_model=TaskState)
def get_task(task_id: str):
    task = task_store.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"Task with ID '{task_id}' not found.")
    return task


@api_router.post("/tasks/{task_id}/approve", response_model=TaskState)
async def submit_approval_decision(task_id: str, decision: ApprovalDecision):
    task = await task_agent.handle_approval_decision(
        task_id=task_id, approved=decision.approved, feedback=decision.feedback
    )
    if not task:
        raise HTTPException(status_code=404, detail=f"Task with ID '{task_id}' not found.")
    return task


@api_router.post("/tasks/{task_id}/retry", response_model=TaskState)
async def retry_task(task_id: str):
    task = await task_agent.retry_blocked_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"Task with ID '{task_id}' not found.")
    return task


@api_router.get("/transit/journey")
def search_karnataka_journey(
    origin: str = Query(..., description="Origin stop or city"),
    destination: str = Query(..., description="Destination stop or city"),
    mode: str = Query("all", description="all, metro, or bus"),
    step_free_only: bool = Query(False, description="Require step-free access"),
):
    return find_bangalore_journeys(
        origin_query=origin,
        destination_query=destination,
        routes=transit_db.network.get("routes", {}),
        stops=transit_db.network.get("stops", {}),
        mode_filter=mode,
        step_free_only=step_free_only,
    )


@api_router.get("/transit/network")
def get_transit_network():
    return {
        "summary": transit_db.get_network_summary(),
        "network": transit_db.network,
        "custom_datasets": list(transit_db.custom_datasets.keys()),
        "generated_reports": transit_db.generated_reports,
        "submitted_proposals": transit_db.submitted_proposals,
    }


@api_router.post("/transit/ingest")
def ingest_transit_dataset(request: TransitIngestRequest):
    if not request.name.strip():
        raise HTTPException(status_code=400, detail="Dataset name cannot be empty.")
    record = transit_db.ingest_custom_data(request.name.strip(), request.data)
    return {"status": "ingested", "name": record["name"], "ingested_at": record["ingested_at"]}


@api_router.post("/reset")
def reset_database():
    transit_db.reset()
    task_store.clear()
    return {"status": "success", "message": "Transit state and tasks reset to initial state."}
