from typing import Any, Dict, List, Optional
from app.models.task import ApprovalRequest, TaskStep, TaskState, StepStatus, TaskStatus
from app.models.tool import ToolCategory
from app.tools.base import BaseTool


class ApprovalManager:
    """
    Implements Section 5: Approval and External Effects.
    Enforces human-in-the-loop validation for consequential actions:
    - Messaging / Publishing
    - Financial payments / orders
    - Destructive deletions / overwrites
    - Permission / Access changes
    - Legal / Financial form submissions
    """

    @staticmethod
    def is_consequential_tool(tool: BaseTool) -> bool:
        return tool.category == ToolCategory.CONSEQUENTIAL

    @classmethod
    def requires_approval(
        cls,
        tool: BaseTool,
        parameters: Dict[str, Any],
        pre_authorized_actions: List[str]
    ) -> bool:
        """
        Check if an action requires pausing for user approval.
        If the user has already explicitly authorized that exact action in the current context,
        do not ask again.
        """
        if not cls.is_consequential_tool(tool):
            return False

        # Check explicit prior authorizations
        # Signatures can be 'tool_name' or 'tool_name:target' or 'tool_name:recipient'
        if tool.name in pre_authorized_actions:
            return False

        recipient = parameters.get("recipient")
        if recipient and f"{tool.name}:{recipient}" in pre_authorized_actions:
            return False

        invoice_id = parameters.get("invoice_id")
        if invoice_id and f"{tool.name}:{invoice_id}" in pre_authorized_actions:
            return False

        target = (
            parameters.get("path")
            or parameters.get("contact_id")
            or parameters.get("event_id")
            or parameters.get("target_routes")
        )
        if target and f"{tool.name}:{target}" in pre_authorized_actions:
            return False

        return True

    @classmethod
    def build_approval_request(cls, step: TaskStep, tool: BaseTool) -> ApprovalRequest:
        """
        Builds clear approval payload:
        - Exact action proposed
        - Relevant content, recipient, amount, or target
        - Clear Yes/No approval prompt
        """
        params = step.parameters
        recipient = params.get("recipient")
        amount = f"${float(params['amount']):.2f}" if "amount" in params else None
        target = (
            params.get("path")
            or params.get("event_id")
            or params.get("contact_id")
            or params.get("invoice_id")
            or params.get("target_routes")
        )
        content = params.get("body") or params.get("notes") or params.get("content") or params.get("recommended_option")

        # Generate descriptive impact summary
        reason = tool.consequential_reason.value if tool.consequential_reason else "external_effect"
        if tool.name == "send_email":
            impact = f"External message will be permanently dispatched to '{recipient}' with subject '{params.get('subject')}'."
        elif tool.name == "process_payment":
            impact = f"Financial transaction will debit {amount} for invoice '{target}' payable to '{params.get('vendor')}'."
        elif tool.name == "submit_authority_proposal":
            impact = (
                f"Formal route optimization proposal '{params.get('proposal_title')}' for routes '{target}' "
                f"will be submitted to the Transport Authority for field check, accessibility review, and public consultation "
                f"(no live timetable will be changed)."
            )
        elif tool.name in ["delete_file", "delete_calendar_event", "delete_customer_record"]:
            impact = f"Permanent data deletion on resource: '{target}'."
        else:
            impact = f"Significant external action '{tool.name}' affecting target '{target or recipient or 'system'}'."

        return ApprovalRequest(
            step_id=step.step_id,
            action=tool.name,
            target=str(target) if target else None,
            recipient=str(recipient) if recipient else None,
            amount=amount,
            content=str(content) if content else None,
            impact_description=impact,
            proposed_tool=tool.name,
            proposed_parameters=params,
            prompt_for_approval=f"Do you approve executing '{tool.name}'? Please confirm with Yes or No."
        )

    @staticmethod
    def apply_approval_decision(task: TaskState, step: TaskStep, approved: bool, feedback: Optional[str] = None):
        """
        Updates task and step state following user approval decision.
        """
        step.approval_granted = approved
        task.pending_approval = None
        task.approval_required = False

        if approved:
            task.log_event(
                "approval_granted",
                f"User approved execution of step {step.step_id} ({step.description})",
                {"step_id": step.step_id, "tool": step.tool_name, "feedback": feedback}
            )
            task.status = TaskStatus.IN_PROGRESS
        else:
            step.status = StepStatus.SKIPPED
            step.result = f"Action declined by user: {feedback or 'User denied approval'}"
            task.log_event(
                "approval_denied",
                f"User rejected execution of step {step.step_id} ({step.description})",
                {"step_id": step.step_id, "tool": step.tool_name, "feedback": feedback}
            )
