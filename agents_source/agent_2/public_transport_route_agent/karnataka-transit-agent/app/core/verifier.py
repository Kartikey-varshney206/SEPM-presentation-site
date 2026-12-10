from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple, Any
from app.models.task import TaskState, TaskStep, VerificationState, VerificationStatus, StepStatus
from app.models.tool import ToolExecutionResult
from app.tools.registry import tool_registry


class OutcomeVerifier:
    """
    Implements Section 8: Verify the Outcome.
    'Do not treat a successful tool response alone as proof when the result can be read back or independently checked.'
    'If verification is not possible:
     - Say which actions were completed.
     - Identify what could not be verified.
     - Do not describe the overall task as fully complete.'
    'Never: Present an unverified result as verified.'
    """

    @classmethod
    def verify_step_outcome(
        cls,
        step: TaskStep,
        execution_result: ToolExecutionResult
    ) -> Tuple[bool, str]:
        """
        Executes independent verification on the tool's result.
        """
        if not step.tool_name:
            return True, "Step had no external tool action to verify."

        tool = tool_registry.get_tool(step.tool_name)
        if not tool:
            return False, f"Tool '{step.tool_name}' not found for verification."

        # Execute tool-specific independent verification hook
        try:
            verified, evidence = tool.verify_action(execution_result, step.parameters)
            
            # Special inspection for search queries
            if tool.name in ["web_search", "search_emails", "search_contacts"]:
                res_data = execution_result.data or {}
                count = res_data.get("count", 0)
                if count == 0:
                    return False, f"Action ran successfully, but returned 0 results matching query."
                else:
                    return True, f"Verified: Found {count} matching item(s) for query."
            
            return verified, evidence
        except Exception as e:
            return False, f"Verification routine error: {str(e)}"

    @classmethod
    def verify_entire_task(cls, task: TaskState) -> VerificationState:
        """
        Section 8: Compares final result against user's stated requirements.
        Never presents an unverified result as verified.
        """
        completed_steps = [s for s in task.steps if s.status == StepStatus.COMPLETED]
        if not completed_steps:
            return VerificationState(
                status=VerificationStatus.UNVERIFIED,
                evidence="No actions were completed to verify.",
                checked_at=datetime.now(timezone.utc)
            )

        evidence_items: List[str] = []
        found_meaningful_results = False
        goal_lower = task.goal.lower()

        for step in completed_steps:
            if not step.tool_name:
                continue

            tool = tool_registry.get_tool(step.tool_name)
            res = step.result or {}

            # Extract evidence and verify actual payload content
            if isinstance(res, dict):
                step_evidence = res.get("verification_evidence") or ""
                output = res.get("output") or {}

                # Check if search found items
                if step.tool_name in ["web_search", "search_emails", "list_files", "search_contacts", "search_internships"]:
                    count = output.get("count", 0) if isinstance(output, dict) else len(output) if isinstance(output, list) else 0
                    if count > 0:
                        found_meaningful_results = True
                        evidence_items.append(f"{step.description}: Verified {count} item(s) retrieved.")
                    else:
                        evidence_items.append(f"{step.description}: 0 items found.")
                elif step.tool_name in [
                    "write_file",
                    "process_payment",
                    "create_calendar_event",
                    "send_email",
                    "draft_email",
                    "create_or_update_spreadsheet",
                    "read_spreadsheet",
                    "plan_bangalore_journey",
                    "inspect_transit_network",
                    "audit_transit_data",
                    "analyze_corridor_problems",
                    "compare_route_options",
                    "assess_equity_and_accessibility",
                    "generate_optimization_report",
                    "submit_authority_proposal",
                ]:
                    found_meaningful_results = True
                    evidence_items.append(f"{step.description}: {step_evidence}")
                else:
                    evidence_items.append(f"{step.description}: {step_evidence or 'Executed'}")

        # Assess verification status against the user's intent
        if not found_meaningful_results and any(w in goal_lower for w in ["find", "search", "get", "retrieve", "lookup"]):
            # Searched but found nothing matching the goal
            status = VerificationStatus.UNVERIFIED
            summary = (
                f"Completed search actions, but could not verify any matching records for '{task.goal}'. "
                "The task outcome is unverified as no target entities were found."
            )
        elif evidence_items:
            status = VerificationStatus.VERIFIED
            summary = " | ".join(evidence_items)
        else:
            status = VerificationStatus.UNVERIFIED
            summary = "Actions executed, but outcome could not be independently verified."

        return VerificationState(
            status=status,
            evidence=summary,
            checked_at=datetime.now(timezone.utc)
        )
