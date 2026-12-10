# Flight Route Optimization Agent (multi-agent)

A terminal-based multi-agent system that optimizes flight paths, built on Gemini's free tier.
It finds the best route between two airports for a chosen objective (distance, time, fuel or cost),
avoids closed airspace, accounts for headwinds and stops, and compares alternatives.

All data (airports, airways, winds, closures, aircraft performance) is simulated.

## Agents

| Role | Name | Responsibility | Tools |
|------|------|----------------|-------|
| Main agent | **FlightRouteOptimizationAgent** | Talks to the user, plans the workflow, delegates, writes the final recommendation | delegate functions only |
| Sub-agent | **OptimizerAgent** | Finds the best route using Dijkstra's algorithm for an objective | `optimize_route` |
| Sub-agent | **RouteSearchAgent** | Lists airport codes, finds alternative candidate routes | `find_candidate_routes`, `list_airports` |
| Sub-agent | **FuelCostAgent** | Distance, time, fuel and cost for a given route and aircraft | `estimate_route_metrics` |
| Sub-agent | **WeatherAgent** | Weather and headwinds along a route | `get_route_weather` |
| Sub-agent | **AirspaceAgent** | Checks for closed or restricted legs | `check_airspace` |

## How it works

The main agent has no data tools. Its tools are five "delegate" functions (`ask_optimizer_agent`,
`ask_route_search_agent`, `ask_fuel_cost_agent`, `ask_weather_agent`, `ask_airspace_agent`).
When the model calls one, the request goes to that sub-agent, which is a separate model call with its
own instruction and its own small tool set. The sub-agent's reply goes back to the main agent, which
writes the final answer. Delegations print to the terminal as
`[FlightRouteOptimizationAgent -> OptimizerAgent] ...` so you can see the routing.

The maths is done in plain Python (`tools.py`), not by the model:
- Great-circle distance between airports (haversine formula)
- Ground speed = cruise speed minus headwind, giving wind-adjusted flight time and fuel
- A fixed per-leg overhead (taxi, climb, landing fee), so extra stops are not free
- Route optimization with Dijkstra's algorithm, where the edge weight is the chosen objective

## Setup (Windows PowerShell)

```powershell
cd flight-route-optimizer
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:GEMINI_API_KEY = "paste-your-key-here"
python main.py
```

- Free key: https://aistudio.google.com/apikey
- If PowerShell blocks the activate script: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`
- If `python` isn't recognized, use `py`
- Set the key in the same PowerShell window you run the script from; never put it in the code

## Files

| File | Purpose |
|------|---------|
| `main.py` | Terminal chat loop (entry point) |
| `agents.py` | Main agent, sub-agents, delegate functions, instructions |
| `tools.py` | Distance, fuel, weather, airspace and Dijkstra functions |
| `data.py` | Mock airports, airway segments, winds, closures, aircraft |

## Airports in the mock network

BLR, DEL, BOM, MAA, HYD, CCU, COK, AMD, GOI, DXB, SIN. Aircraft: A320, B737, A350.
The direct BLR to DEL segment is closed in the mock data, so the optimizer must route around it.

## Test conversations

1. "Find the most fuel-efficient route from BLR to DEL." (direct segment is closed, so it detours)
2. "Fastest route from MAA to DXB on an A350?" (compares via stops using time)
3. "Compare cheapest vs fastest from BLR to CCU." (OptimizerAgent runs once per objective)
4. "What are the winds on the route BLR, HYD, DEL?" (WeatherAgent)
5. "Is BLR to DEL direct usable?" (AirspaceAgent)
6. "Optimize a route from XYZ to DEL." (should say XYZ is unknown and list valid airports)

## Troubleshooting

- **Model not found / not on free tier:** change `MODEL` in `agents.py` (e.g. `gemini-2.5-flash`).
- **429 / quota errors:** free-tier rate limit. This design makes several model calls per message,
  so wait a minute and retry.
- **Privacy:** keep using mock data; free-tier content may be used to improve Google products.

## Next steps

- Replace mock data with real airways, wind forecasts and NOTAMs
- Add waypoints along each leg instead of airport-to-airport hops
- Add aircraft range limits and payload-dependent fuel burn
- Add a map visualization of the chosen route
