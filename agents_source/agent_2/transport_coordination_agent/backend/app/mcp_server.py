"""Layer 5: Model Context Protocol (MCP) Server & Agent-to-Agent (A2A) Directory."""

import asyncio
from typing import Any

from mcp.server.mcpserver import MCPServer

from .config import settings
from .rag import store
from .sandbox import run_transfer_simulation_sandbox
from .schemas import A2AAgentCard, GeoPoint
from .tools_geo import (
    google_compute_transit_and_traffic,
    google_search_place,
    osm_audit_station_walkability,
    tavily_check_live_alerts,
)

mcp = MCPServer("namma-relay-transit-mcp")

A2A_AGENT_CARDS: list[A2AAgentCard] = [
    A2AAgentCard(
        agent_id="nammarelay-brain-orchestrator",
        name="NammaRelay Chief Coordinator",
        role="Multi-Modal Transfer Strategist",
        model=settings.brain_model,
        capabilities=[
            "transfer_breakage_prediction",
            "auto_pivot_plan_b",
            "dispatcher_hold_tradeoff",
        ],
    ),
    A2AAgentCard(
        agent_id="bmtc-routes-watcher",
        name="BMTC & Google Transit Specialist",
        role="Bus/Metro/Rail Route & Congestion Analyst",
        model=settings.tool_model,
        capabilities=[
            "google_routes_transit_v2",
            "traffic_congestion_ratio",
            "feeder_headway_scoring",
        ],
    ),
    A2AAgentCard(
        agent_id="osm-gate-auditor",
        name="OSM Walkway & Gate Auditor",
        role="Station Exit, FOB & Pedestrian Safety Verifier",
        model=settings.worker_model,
        capabilities=[
            "osm_overpass_crossing_audit",
            "subway_entrance_mapping",
            "last_mile_safety_notes",
        ],
    ),
    A2AAgentCard(
        agent_id="rail-metro-pulse-analyst",
        name="Rail & Metro Disruption Analyst",
        role="Delay Shock & Contingency Advisor",
        model=settings.worker_model,
        capabilities=[
            "disruption_severity_scoring",
            "tavily_live_bulletin_lookup",
            "suburban_rail_bypass_ideas",
        ],
    ),
    A2AAgentCard(
        agent_id="sandbox-risk-simulator",
        name="Python Sandbox Risk Simulator",
        role="Monte Carlo Transfer Survival Modeler",
        model="restricted-python-subprocess",
        capabilities=[
            "ast_validated_simulation",
            "survival_score_pct",
            "feeder_hold_payoff_math",
        ],
    ),
]


@mcp.tool()
async def resolve_bengaluru_place(place_query: str) -> dict[str, Any]:
    """Resolve any Bengaluru station, landmark, or area using Google Places API (New) with OSM fallback."""
    pt = await google_search_place(place_query)
    return pt.model_dump() if pt else {"error": f"Could not resolve '{place_query}' in Bengaluru."}


@mcp.tool()
async def compute_google_transit_and_traffic(
    origin_lat: float,
    origin_lng: float,
    origin_name: str,
    dest_lat: float,
    dest_lng: float,
    dest_name: str,
) -> dict[str, Any]:
    """Fetch live multi-modal transit routes and traffic congestion ratio via Google Routes API v2."""
    return await google_compute_transit_and_traffic(
        GeoPoint(lat=origin_lat, lng=origin_lng, name=origin_name),
        GeoPoint(lat=dest_lat, lng=dest_lng, name=dest_name),
    )


@mcp.tool()
async def audit_osm_station_walkability(lat: float, lng: float, hub_name: str) -> dict[str, Any]:
    """Audit pedestrian walkways, crossings, metro exits, and bus stops within 350m using OpenStreetMap."""
    audit = await osm_audit_station_walkability(lat, lng, hub_name)
    return audit.model_dump()


@mcp.tool()
async def query_bengaluru_transit_memory(query: str, top_k: int = 3) -> list[dict[str, str]]:
    """Search Chroma vector RAG memory for Bengaluru Metro, BMTC Feeder, and Railway coordination rules."""
    return await store.search_knowledge(query, top_k=top_k)


@mcp.tool()
def simulate_transfer_survival_sandbox(
    leg_count: int,
    congestion_ratio: float,
    disruption_severity: float,
    walk_crossings: int,
    base_buffer_minutes: float,
    estimated_arriving_riders: int = 85,
) -> dict[str, Any]:
    """Execute a sandboxed Monte Carlo transfer survival & feeder hold simulation."""
    res = run_transfer_simulation_sandbox(
        leg_count=leg_count,
        congestion_ratio=congestion_ratio,
        disruption_severity=disruption_severity,
        walk_crossings=walk_crossings,
        base_buffer_minutes=base_buffer_minutes,
        estimated_arriving_riders=estimated_arriving_riders,
    )
    return res.model_dump()


@mcp.tool()
async def check_live_disruption_feed(query: str) -> str:
    """Check optional Tavily live transit disruption bulletins for Bengaluru."""
    return await tavily_check_live_alerts(query)


if __name__ == "__main__":
    asyncio.run(store.ensure_seeded())
    mcp.run()
