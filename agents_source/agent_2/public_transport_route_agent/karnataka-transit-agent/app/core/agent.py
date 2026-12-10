from datetime import datetime, timezone
from typing import List, Optional
from app.models.task import TaskState, TaskStep, TaskStatus, StepStatus
from app.storage.task_store import task_store
from app.tools.registry import tool_registry
from app.core.planner import TaskPlanner
from app.core.approval import ApprovalManager
from app.core.executor import ActionExecutor
from app.core.verifier import OutcomeVerifier
from app.core.response_builder import ResponseBuilder


class AutonomousTaskAgent:
    """
    Main Autonomous AI Task Agent runtime.
    Moves the user's request from intent to a verified result.
    """

    @classmethod
    async def create_and_start_task(
        cls,
        goal: str,
        constraints: Optional[List[str]] = None,
        auto_execute: bool = True,
        pre_authorized_actions: Optional[List[str]] = None,
        custom_provider: Optional[str] = None,
        custom_api_key: Optional[str] = None
    ) -> TaskState:
        constraints = constraints or []
        pre_authorized_actions = pre_authorized_actions or []

        # 1. Plan and Track the Task (Sections 2 & 4)
        task = await TaskPlanner.create_plan(
            goal=goal,
            constraints=constraints,
            pre_authorized_actions=pre_authorized_actions,
            custom_provider=custom_provider,
            custom_api_key=custom_api_key
        )

        task_store.save(task)

        # 2. Execute with Care (Section 6)
        if auto_execute:
            task = await cls.run_execution_loop(task, pre_authorized_actions)

        return task

    @classmethod
    async def run_execution_loop(
        cls,
        task: TaskState,
        pre_authorized_actions: Optional[List[str]] = None
    ) -> TaskState:
        pre_authorized_actions = pre_authorized_actions or []
        task.status = TaskStatus.IN_PROGRESS
        task.updated_at = datetime.now(timezone.utc)

        for step in task.steps:
            if step.status in [StepStatus.COMPLETED, StepStatus.SKIPPED]:
                continue

            tool = tool_registry.get_tool(step.tool_name) if step.tool_name else None

            # Check Approval for Consequential Actions (Section 5)
            if tool and ApprovalManager.requires_approval(tool, step.parameters, pre_authorized_actions):
                # If approval not granted yet, PAUSE execution
                if step.approval_granted is not True:
                    approval_req = ApprovalManager.build_approval_request(step, tool)
                    task.pending_approval = approval_req
                    task.approval_required = True
                    task.status = TaskStatus.AWAITING_APPROVAL
                    task.final_response = ResponseBuilder.build_summary(task)
                    task.log_event(
                        "paused_for_approval",
                        f"Task paused awaiting user approval for {tool.name}",
                        {"step_id": step.step_id, "action": tool.name}
                    )
                    task_store.save(task)
                    return task

            # Execute Step (Section 6 & 7)
            success, error = ActionExecutor.execute_step(task, step)
            task.updated_at = datetime.now(timezone.utc)

            if not success:
                # Step failed and could not be recovered
                task.status = TaskStatus.BLOCKED
                task.final_response = ResponseBuilder.build_summary(task)
                task_store.save(task)
                return task

        # Check if all steps reached terminal states
        all_done = all(s.status in [StepStatus.COMPLETED, StepStatus.SKIPPED] for s in task.steps)
        if all_done:
            # Verify Outcome (Section 8)
            task.verification = OutcomeVerifier.verify_entire_task(task)
            task.status = TaskStatus.COMPLETED
            task.final_response = ResponseBuilder.build_summary(task)
            task.log_event("task_completed", "All steps completed and verified successfully.")

        task_store.save(task)
        return task

    @classmethod
    async def handle_approval_decision(
        cls,
        task_id: str,
        approved: bool,
        feedback: Optional[str] = None
    ) -> Optional[TaskState]:
        task = task_store.get(task_id)
        if not task:
            return None

        if not task.pending_approval:
            return task

        step_id = task.pending_approval.step_id
        matching_step = next((s for s in task.steps if s.step_id == step_id), None)
        if not matching_step:
            return task

        # Apply approval decision
        ApprovalManager.apply_approval_decision(task, matching_step, approved, feedback)

        # Resume execution loop
        return await cls.run_execution_loop(task)

    @classmethod
    async def retry_blocked_task(cls, task_id: str) -> Optional[TaskState]:
        task = task_store.get(task_id)
        if not task:
            return None

        # Reset blocked steps to pending
        for step in task.steps:
            if step.status == StepStatus.BLOCKED:
                step.status = StepStatus.PENDING
                step.retry_count = 0
                step.error = None

        task.status = TaskStatus.IN_PROGRESS
        return await cls.run_execution_loop(task)


task_agent = AutonomousTaskAgent()
