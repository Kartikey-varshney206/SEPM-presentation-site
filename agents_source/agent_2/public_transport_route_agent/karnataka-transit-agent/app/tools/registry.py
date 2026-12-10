import json
from typing import Dict, List, Optional
from app.tools.base import BaseTool
from app.models.tool import ToolDefinition, ToolCategory
from app.tools.transit_app import (
    PlanJourneyTool,
    InspectTransitNetworkTool,
    AuditTransitDataTool,
    AnalyzeCorridorProblemsTool,
    CompareRouteOptionsTool,
    AssessEquityAndAccessibilityTool,
    GenerateOptimizationReportTool,
    SubmitAuthorityProposalTool,
)


class ToolRegistry:
    def __init__(self):
        self._tools: Dict[str, BaseTool] = {}
        self._register_default_tools()

    def register(self, tool: BaseTool) -> None:
        self._tools[tool.name] = tool

    def get_tool(self, name: str) -> Optional[BaseTool]:
        return self._tools.get(name)

    def list_tools(self) -> List[ToolDefinition]:
        return [tool.to_definition() for tool in self._tools.values()]

    def list_consequential_tools(self) -> List[ToolDefinition]:
        return [tool.to_definition() for tool in self._tools.values() if tool.category == ToolCategory.CONSEQUENTIAL]

    def get_catalog_prompt(self) -> str:
        catalog = []
        for tool in self._tools.values():
            catalog.append({
                "name": tool.name,
                "app": tool.app,
                "description": tool.description,
                "category": tool.category.value,
                "requires_approval": tool.requires_approval,
                "consequential_reason": tool.consequential_reason.value if tool.consequential_reason else None,
                "parameters": tool.parameters_schema,
                "verifier_tool": tool.verifier_tool,
            })
        return json.dumps(catalog, indent=2)

    def _register_default_tools(self):
        self.register(PlanJourneyTool())
        self.register(InspectTransitNetworkTool())
        self.register(AuditTransitDataTool())
        self.register(AnalyzeCorridorProblemsTool())
        self.register(CompareRouteOptionsTool())
        self.register(AssessEquityAndAccessibilityTool())
        self.register(GenerateOptimizationReportTool())
        self.register(SubmitAuthorityProposalTool())


tool_registry = ToolRegistry()
