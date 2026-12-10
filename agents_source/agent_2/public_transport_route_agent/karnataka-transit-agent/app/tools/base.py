from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Tuple
from app.models.tool import ToolCategory, ConsequentialReason, ToolDefinition, ToolExecutionResult


class BaseTool(ABC):
    name: str
    app: str
    description: str
    category: ToolCategory = ToolCategory.READ_ONLY
    consequential_reason: Optional[ConsequentialReason] = None
    verifier_tool: Optional[str] = None
    parameters_schema: Dict[str, Any] = {}

    @property
    def requires_approval(self) -> bool:
        return self.category == ToolCategory.CONSEQUENTIAL

    def to_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name=self.name,
            app=self.app,
            description=self.description,
            category=self.category,
            consequential_reason=self.consequential_reason,
            parameters=self.parameters_schema,
            verifier_tool=self.verifier_tool,
            requires_approval=self.requires_approval
        )

    def check_prerequisites(self, parameters: Dict[str, Any], context: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """
        Verify that prerequisites are satisfied before executing.
        Section 6: Confirm that prerequisites are met.
        """
        return True, None

    @abstractmethod
    def execute(self, parameters: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> ToolExecutionResult:
        """
        Execute the tool action with given parameters.
        Must return ToolExecutionResult.
        """
        pass

    def verify_action(self, execution_result: ToolExecutionResult, parameters: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Section 8: Verify the outcome using the strongest available evidence.
        Default verification hook; can be overridden by specific tools.
        """
        if not execution_result.success:
            return False, f"Action failed: {execution_result.error}"
        return True, f"Action executed successfully: {execution_result.verification_hint or 'Standard response verified'}"
