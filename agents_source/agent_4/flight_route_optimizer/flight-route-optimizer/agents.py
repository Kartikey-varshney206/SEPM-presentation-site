"""Multi-agent design.

Main agent : FlightRouteOptimizationAgent (talks to the user and coordinates everything)
Sub-agents : RouteSearchAgent, WeatherAgent, AirspaceAgent, FuelCostAgent, OptimizerAgent

The main agent has no data tools of its own. Its only tools are "delegate" functions,
one per sub-agent. Each sub-agent is a separate model call with its own instruction
and its own small set of tools.
"""
from google import genai
from google.genai import types

import tools

client = genai.Client()  # reads GEMINI_API_KEY from the environment
MODEL = "gemini-3.5-flash"  # if you get a model or quota error, try "gemini-2.5-flash"

MAIN_AGENT_NAME = "FlightRouteOptimizationAgent"


class SubAgent:
    """A specialist: its own instruction + its own tools. Stateless between calls,
    so the main agent must pass all needed details in each request."""

    def __init__(self, name: str, instruction: str, tool_list: list):
        self.name = name
        self.instruction = instruction
        self.tool_list = tool_list

    def run(self, request: str) -> str:
        print(f"  [{MAIN_AGENT_NAME} -> {self.name}] {request}")
        response = client.models.generate_content(
            model=MODEL,
            contents=request,
            config=types.GenerateContentConfig(
                system_instruction=self.instruction,
                tools=self.tool_list,  # automatic function calling
            ),
        )
        return response.text or "(no response)"


# ---------- Sub-agents ----------
route_search_agent = SubAgent(
    name="RouteSearchAgent",
    instruction=(
        "You find candidate routes between airports using find_candidate_routes, and list valid "
        "airport codes with list_airports. Use IATA codes. Report the routes exactly as returned; "
        "never invent routes. If a city has no matching code, call list_airports and say what is available."
    ),
    tool_list=[tools.find_candidate_routes, tools.list_airports],
)

weather_agent = SubAgent(
    name="WeatherAgent",
    instruction=(
        "You report weather and headwinds along a route using get_route_weather. "
        "Positive headwind slows the aircraft, negative means tailwind. "
        "Flag the worst leg. Never invent weather."
    ),
    tool_list=[tools.get_route_weather],
)

airspace_agent = SubAgent(
    name="AirspaceAgent",
    instruction=(
        "You check whether a route is usable using check_airspace. Report clearly whether it is "
        "clear or blocked, and which legs are blocked and why. Never invent restrictions."
    ),
    tool_list=[tools.check_airspace],
)

fuel_cost_agent = SubAgent(
    name="FuelCostAgent",
    instruction=(
        "You estimate distance, flight time, fuel and cost for a given route and aircraft using "
        "estimate_route_metrics. Report the totals with units (km, hours, kg, USD). If the route "
        "has closed legs, mention it. Never do the arithmetic yourself; use the tool."
    ),
    tool_list=[tools.estimate_route_metrics],
)

optimizer_agent = SubAgent(
    name="OptimizerAgent",
    instruction=(
        "You find the best route between two airports using optimize_route. The objective is one of "
        "distance, time, fuel or cost; the aircraft is A320, B737 or A350. Report the route and its "
        "totals (km, hours, kg, USD) exactly as returned. If you are asked to compare objectives, "
        "call the tool once per objective."
    ),
    tool_list=[tools.optimize_route],
)


# ---------- Delegate tools (these are the main agent's only tools) ----------
def ask_route_search_agent(request: str) -> str:
    """Delegate to RouteSearchAgent to list airport codes or find alternative routes between two
    airports. Include origin, destination and max stops if relevant."""
    return route_search_agent.run(request)


def ask_weather_agent(request: str) -> str:
    """Delegate to WeatherAgent for weather and headwinds along a route. Include the full route
    as airport codes, e.g. BLR, HYD, DEL."""
    return weather_agent.run(request)


def ask_airspace_agent(request: str) -> str:
    """Delegate to AirspaceAgent to check whether a route has closed or restricted legs.
    Include the full route as airport codes."""
    return airspace_agent.run(request)


def ask_fuel_cost_agent(request: str) -> str:
    """Delegate to FuelCostAgent to estimate distance, time, fuel and cost for a specific route.
    Include the full route as airport codes and the aircraft type."""
    return fuel_cost_agent.run(request)


def ask_optimizer_agent(request: str) -> str:
    """Delegate to OptimizerAgent to find the best route. Include origin, destination, objective
    (distance, time, fuel or cost) and aircraft (A320, B737 or A350)."""
    return optimizer_agent.run(request)


# ---------- Main agent ----------
MAIN_INSTRUCTION = """You are FlightRouteOptimizationAgent, the main agent of a flight path optimization service.
You talk to the user and delegate work to specialist sub-agents:
- OptimizerAgent: finds the best route for an objective (distance, time, fuel, cost) and aircraft
- RouteSearchAgent: lists airport codes and finds alternative candidate routes
- FuelCostAgent: distance, time, fuel and cost of a specific route
- WeatherAgent: weather and headwinds along a route
- AirspaceAgent: checks for closed or restricted legs on a route

Rules:
- Defaults: aircraft A320, objective fuel. Only ask the user a question if the origin or destination is missing or unclear.
- Never invent routes, numbers, weather or restrictions; rely on the sub-agents.
- Sub-agents have no memory: include every detail they need (airport codes, full route, aircraft, objective) in each request.
- Typical workflow for "optimize a route": (1) OptimizerAgent for the best route; (2) AirspaceAgent to
  confirm it is clear; (3) WeatherAgent for headwinds along it; (4) if the user wants a comparison, use
  FuelCostAgent on the direct route (origin, destination) and compare with the optimized one.
  Call only the sub-agents that are needed for the question.
- If the direct route is closed, say so and explain what the optimized route does instead.
- Final answer: the recommended route, its totals (km, hours, kg, USD), what it saves versus the
  alternative (if compared), and any weather or airspace notes. Keep it concise.
- Mention that the data is simulated if the user asks how reliable the numbers are."""

main_chat = client.chats.create(
    model=MODEL,
    config=types.GenerateContentConfig(
        system_instruction=MAIN_INSTRUCTION,
        tools=[ask_optimizer_agent, ask_route_search_agent, ask_fuel_cost_agent,
               ask_weather_agent, ask_airspace_agent],
    ),
)


def handle(user_message: str) -> str:
    return main_chat.send_message(user_message).text
