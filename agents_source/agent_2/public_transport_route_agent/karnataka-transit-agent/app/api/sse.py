import asyncio
import json
from typing import AsyncGenerator
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from app.storage.task_store import task_store
from app.models.task import TaskStatus

sse_router = APIRouter(tags=["Events"])


@sse_router.get("/tasks/{task_id}/events")
async def stream_task_events(task_id: str):
    """
    Server-Sent Events (SSE) stream for real-time task updates,
    milestone progress, and human approval notifications.
    """
    task = task_store.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    async def event_generator() -> AsyncGenerator[str, None]:
        last_event_count = 0
        while True:
            current_task = task_store.get(task_id)
            if not current_task:
                break

            events = current_task.event_log
            if len(events) > last_event_count:
                for ev in events[last_event_count:]:
                    payload = {
                        "task_id": current_task.task_id,
                        "status": current_task.status.value,
                        "approval_required": current_task.approval_required,
                        "pending_approval": current_task.pending_approval.model_dump() if current_task.pending_approval else None,
                        "verification": current_task.verification.model_dump(),
                        "event": ev
                    }
                    yield f"data: {json.dumps(payload)}\n\n"
                last_event_count = len(events)

            # If task reached terminal or paused state
            if current_task.status in [TaskStatus.COMPLETED, TaskStatus.BLOCKED, TaskStatus.FAILED, TaskStatus.AWAITING_APPROVAL]:
                yield f"data: {json.dumps({'type': 'state_change', 'status': current_task.status.value, 'final_response': current_task.final_response})}\n\n"
                if current_task.status != TaskStatus.AWAITING_APPROVAL:
                    break

            await asyncio.sleep(0.5)

    return StreamingResponse(event_generator(), media_type="text/event-stream")
