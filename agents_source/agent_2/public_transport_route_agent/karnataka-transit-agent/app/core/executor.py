from typing import Any, Dict, Optional, Tuple
from app.models.task import TaskState, TaskStep, StepStatus, TaskStatus
from app.models.tool import ToolExecutionResult
from app.tools.registry import tool_registry
from app.core.verifier import OutcomeVerifier
from app.config import settings


class ActionExecutor:
    """
    Implements Section 6 (Execute with Care) and Section 7 (Handle Failures and Recover).
    """

    @classmethod
    def execute_step(cls, task: TaskState, step: TaskStep) -> Tuple[bool, Optional[str]]:
        """
        Executes a single planned task step with prerequisite checking, idempotency,
        error handling, and verification.
        """
        if not step.tool_name:
            step.status = StepStatus.COMPLETED
            step.result = "Step executed without external tool action."
            task.log_event("step_completed", f"Completed non-tool step {step.step_id}")
            return True, None

        tool = tool_registry.get_tool(step.tool_name)
        if not tool:
            step.status = StepStatus.BLOCKED
            step.error = f"Tool '{step.tool_name}' is not registered or available in current session."
            task.log_event("step_failed", step.error, {"step_id": step.step_id})
            return False, step.error

        # 1. Prerequisite Checking (Section 6.1)
        prereq_ok, prereq_msg = tool.check_prerequisites(step.parameters, {"task_id": task.task_id})
        if not prereq_ok:
            step.status = StepStatus.BLOCKED
            step.error = f"Prerequisite check failed: {prereq_msg}"
            task.log_event("prerequisite_failed", step.error, {"step_id": step.step_id})
            return False, step.error

        # 2. Idempotency Check (Section 6: Do not run duplicate actions)
        if step.status == StepStatus.COMPLETED:
            task.log_event("step_skipped", f"Step {step.step_id} already marked completed, skipping duplicate execution.")
            return True, None

        step.status = StepStatus.IN_PROGRESS
        task.log_event("step_started", f"Executing step {step.step_id} ({step.description}) using tool '{tool.name}'")

        # 3. Tool Invocation with minimal necessary parameters (Section 6.2)
        try:
            exec_result: ToolExecutionResult = tool.execute(step.parameters, {"task_id": task.task_id})
        except Exception as ex:
            exec_result = ToolExecutionResult(
                success=False,
                error=f"Tool invocation exception: {str(ex)}"
            )

        # 4. Handle Failures and Recover (Section 7)
        if not exec_result.success:
            return cls._handle_failure(task, step, tool, exec_result)

        # 5. Outcome Verification (Section 8)
        verified, evidence = OutcomeVerifier.verify_step_outcome(step, exec_result)
        
        step.status = StepStatus.COMPLETED
        step.result = {
            "output": exec_result.data,
            "verification_evidence": evidence,
            "warning": exec_result.warning
        }
        
        task.log_event(
            "step_completed",
            f"Step {step.step_id} finished successfully. Evidence: {evidence}",
            {"step_id": step.step_id, "verified": verified}
        )
        return True, None

    @classmethod
    def _handle_failure(
        cls,
        task: TaskState,
        step: TaskStep,
        tool: Any,
        exec_result: ToolExecutionResult
    ) -> Tuple[bool, str]:
        """
        Analyzes error, manages safe retries, and blocks cleanly if recovery is not possible.
        """
        err_msg = exec_result.error or "Unknown tool execution failure."
        step.error = err_msg

        # Determine if retry is safe (Section 7: Retry only when error suggests retry is safe)
        is_safe_to_retry = "insufficient funds" not in err_msg.lower() and "not found" not in err_msg.lower()

        if is_safe_to_retry and step.retry_count < settings.MAX_RETRIES:
            step.retry_count += 1
            task.log_event(
                "step_retry",
                f"Retrying step {step.step_id} (attempt {step.retry_count}/{settings.MAX_RETRIES}) after error: {err_msg}",
                {"step_id": step.step_id, "attempt": step.retry_count}
            )
            # Re-attempt invocation once
            try:
                retry_result = tool.execute(step.parameters, {"task_id": task.task_id})
                if retry_result.success:
                    verified, evidence = OutcomeVerifier.verify_step_outcome(step, retry_result)
                    step.status = StepStatus.COMPLETED
                    step.result = {
                        "output": retry_result.data,
                        "verification_evidence": evidence
                    }
                    task.log_event("step_completed", f"Step {step.step_id} succeeded on retry.")
                    return True, None
            except Exception as e:
                err_msg = str(e)

        # Safe recovery not possible: mark blocked per Section 7
        step.status = StepStatus.BLOCKED
        task.status = TaskStatus.BLOCKED
        task.log_event(
            "step_blocked",
            f"Step {step.step_id} blocked. Failed: {err_msg}. Work completed so far preserved.",
            {"step_id": step.step_id, "error": err_msg}
        )
        return False, err_msg
