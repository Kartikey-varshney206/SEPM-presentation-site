import os
from typing import Any, Dict, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from app.tools.registry import tool_registry
from app.storage.transit_db import transit_db

mcp_router = APIRouter(prefix="/mcp", tags=["Model Context Protocol (MCP)"])


class MCPToolCallRequest(BaseModel):
    name: str
    arguments: Dict[str, Any] = Field(default_factory=dict)


class MCPToolCallResponse(BaseModel):
    tool: str
    success: bool
    data: Optional[Any] = None
    error: Optional[str] = None
    verification_hint: Optional[str] = None


@mcp_router.get("/info")
def get_mcp_server_info():
    return {
        "mcp_version": "2024-11-05",
        "server_info": {"name": "karnataka-transit-agent-mcp", "version": "1.0.0"},
        "capabilities": {"tools": {"listChanged": True}, "resources": {"subscribe": False, "listChanged": True}},
    }


@mcp_router.get("/tools")
@mcp_router.post("/tools/list")
def list_mcp_tools():
    tools = []
    for tool_def in tool_registry.list_tools():
        tools.append({
            "name": tool_def.name,
            "description": tool_def.description,
            "inputSchema": {
                "type": "object",
                "properties": tool_def.parameters,
                "required": [k for k, v in tool_def.parameters.items() if isinstance(v, dict) and v.get("required") is True],
            },
            "category": tool_def.category.value,
            "requiresApproval": tool_def.requires_approval,
        })
    return {"tools": tools}


@mcp_router.post("/tools/call", response_model=MCPToolCallResponse)
def call_mcp_tool(request: MCPToolCallRequest):
    tool = tool_registry.get_tool(request.name)
    if not tool:
        raise HTTPException(status_code=404, detail=f"Tool '{request.name}' not found.")
    result = tool.execute(request.arguments)
    return MCPToolCallResponse(
        tool=request.name, success=result.success, data=result.data, error=result.error, verification_hint=result.verification_hint
    )


@mcp_router.get("/resources")
def list_mcp_resources():
    resources = [
        {
            "uri": "transit://network/default",
            "name": transit_db.network.get("network_name", "Karnataka Transit Network"),
            "mimeType": "application/json",
            "description": f"{len(transit_db.network.get('routes', {}))} routes, {len(transit_db.network.get('stops', {}))} stops",
        },
        {
            "uri": "transit://reports",
            "name": "Generated 7-Section Transit Optimization Reports",
            "mimeType": "application/json",
            "description": f"Optimization reports ({len(transit_db.generated_reports)} items)",
        },
    ]
    static_sheets = os.path.join("app", "static", "spreadsheets")
    if os.path.exists(static_sheets):
        for f in os.listdir(static_sheets):
            if f.endswith(".csv"):
                resources.append({"uri": f"spreadsheet://{f}", "name": f, "mimeType": "text/csv", "description": f"CSV export: {f}"})
    return {"resources": resources}
