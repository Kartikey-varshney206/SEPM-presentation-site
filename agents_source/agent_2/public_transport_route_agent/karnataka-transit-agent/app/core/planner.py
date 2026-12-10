from typing import List, Optional
from app.models.task import TaskState, TaskStep, StepStatus, TaskStatus
from app.models.tool import ToolCategory
from app.tools.registry import tool_registry
from app.core.approval import ApprovalManager
from app.core.llm import llm_client


class TaskPlanner:
    """
    Implements Section 2 (Understand the Request) and Section 4 (Plan and Track the Task).
    """

    @classmethod
    async def create_plan(
        cls,
        goal: str,
        constraints: Optional[List[str]] = None,
        pre_authorized_actions: Optional[List[str]] = None,
        custom_provider: Optional[str] = None,
        custom_api_key: Optional[str] = None
    ) -> TaskState:
        constraints = constraints or []
        pre_authorized_actions = pre_authorized_actions or []

        task = TaskState(
            goal=goal,
            explicit_constraints=constraints,
            status=TaskStatus.PENDING
        )
        task.log_event("task_created", f"Initialized task with goal: {goal}")

        catalog = tool_registry.get_catalog_prompt()
        raw_steps = await llm_client.generate_plan(
            goal,
            catalog,
            constraints,
            custom_provider=custom_provider,
            custom_api_key=custom_api_key
        )

        steps: List[TaskStep] = []
        any_approval_needed = False

        for item in raw_steps:
            step_id = item.get("step_id", len(steps) + 1)
            tool_name = item.get("tool_name")
            params = item.get("parameters", {})

            is_consequential = False
            if tool_name:
                tool = tool_registry.get_tool(tool_name)
                if tool and tool.category == ToolCategory.CONSEQUENTIAL:
                    is_consequential = True
                    # Check if pre-authorized
                    if ApprovalManager.requires_approval(tool, params, pre_authorized_actions):
                        any_approval_needed = True

            step = TaskStep(
                step_id=step_id,
                description=item.get("description", f"Execute action {tool_name}"),
                tool_name=tool_name,
                parameters=params,
                status=StepStatus.PENDING,
                is_consequential=is_consequential
            )
            steps.append(step)

        task.steps = steps
        task.approval_required = any_approval_needed
        task.log_event("plan_generated", f"Generated action plan with {len(steps)} steps", {"steps_count": len(steps)})
        return task

    @classmethod
    def replan_on_failure(cls, task: TaskState, failed_step: TaskStep, error: str):
        """
        Implements Section 4 & Section 7:
        Update the plan when tool results reveal new requirements or failures.
        If safe recovery is not possible, mark step as blocked and notify user.
        """
        task.log_event("replan_triggered", f"Replanning triggered due to failure on step {failed_step.step_id}: {error}")
        
        # Categorize error
        lower_err = error.lower()
        if "insufficient funds" in lower_err or "permission denied" in lower_err or "not found" in lower_err:
            failed_step.status = StepStatus.BLOCKED
            task.status = TaskStatus.BLOCKED
            task.log_event("step_blocked", f"Step {failed_step.step_id} cannot automatically recover: {error}")
            # Remaining pending steps are paused
        else:
            # Fallback or retry
            failed_step.retry_count += 1
            if failed_step.retry_count > 2:
                failed_step.status = StepStatus.BLOCKED
                task.status = TaskStatus.BLOCKED
