# Multi-Agent Smart Transport System

**Topic 7: Advanced Agentic AI Systems for Transport**
A multi-agent system in which 8 specialised AI agents work together to run a smart city's transport network.
(This also covers project idea #10, *Multi-Agent Smart City Transportation*.)

The project simulates a city with a 6 x 6 grid of junctions and 120 directed roads. The city has morning and evening rush hours, rain and fog, and passengers booking rides. It also has random accidents, a fleet of 16 electric and petrol cars, 2 ambulances and 3 EV charging stations.
The 8 agents sense the city, make decisions and coordinate with each other through a message bus.

**Only Python 3.8+ is needed. There are no external libraries, so there is nothing to install.**

---

## The 8 agents

| # | Agent | Responsibility | AI / algorithm used | File |
|---|-------|----------------|---------------------|------|
| 1 | Traffic Intelligence Agent | Analyzes traffic conditions | Sensor fusion with exponential moving average, congestion classification, congestion index, adaptive signal timing (Webster-style green split), green-corridor signal pre-emption | `agents/agent1_traffic_intelligence.py` |
| 2 | Route Planning Agent | Calculates optimal routes | **A\* search** with an admissible heuristic, live BPR travel-time model, avoids closed roads, emergency routing mode | `agents/agent2_route_planning.py` |
| 3 | Fleet Coordination Agent | Coordinates multiple vehicles | Passenger-to-vehicle assignment (greedy cost matching), trip execution, re-routing around accidents, demand-based fleet rebalancing | `agents/agent3_fleet_coordination.py` |
| 4 | Safety Monitoring Agent | Monitors safety risks | **Automatic Incident Detection** (speed-anomaly detection plus CCTV confirmation), per-road risk scoring, weather speed advisories | `agents/agent4_safety_monitoring.py` |
| 5 | Predictive Analytics Agent | Predicts future demand | **Holt's linear exponential smoothing** (time-series forecasting) per zone, accuracy tracking (MAE against a naive baseline), surge detection | `agents/agent5_predictive_analytics.py` |
| 6 | Emergency Management Agent | Coordinates emergency response | Severity-priority queue, nearest-ambulance dispatch by ETA, green corridor, full incident lifecycle | `agents/agent6_emergency_management.py` |
| 7 | Energy Management Agent | Optimizes fuel and EV charging | Battery monitoring, station choice (drive time plus queue wait), smart charging, time-of-day tariff, trip feasibility check, CO2 accounting | `agents/agent7_energy_management.py` |
| 8 | Decision-Making Agent | Coordinates decisions among agents | **Priority-based conflict resolution** (resource claims), adaptive city policy with hysteresis, system KPIs | `agents/agent8_decision_making.py` |

Each agent is a separate source file that can be **run on its own** with its own demo.

---

## How to run

Open a terminal inside the project folder (the folder that contains `main.py`):

```bash
# 1) Full system: all 8 agents together (4 hours of city time, 07:30 to 11:30)
python main.py

# Longer run that also covers the evening peak, or a different random day
python main.py --minutes 600
python main.py --seed 7 --quiet

# 2) Live web dashboard (map, agents, messages, decisions), then open http://localhost:8000
python main.py --dashboard

# 3) Run ONE agent on its own
python run_agent.py 1          # or: python run_agent.py traffic
python run_agent.py 6          # emergency management demo
python run_agent.py all        # all 8 agent demos one after another
#    (same thing:  python -m agents.agent2_route_planning)

# 4) Tests (17 tests covering every agent)
python -m unittest discover -s tests -v
```

On Windows, use `python`. On Linux/Mac you may need `python3`.

After `python main.py`, results are saved to `outputs/simulation_report.json` and `outputs/kpi_timeline.csv` (you can open the CSV in Excel to make charts).

---

## Architecture

```
                         +-----------------------------+
                         |   8. Decision-Making Agent  |  claims / priorities / policy / KPIs
                         +--------------+--------------+
                                        |
  ==================== MESSAGE BUS  (publish/subscribe events + service requests) ====================
     |            |             |             |             |              |              |
 1.Traffic    2.Route       3.Fleet      4.Safety     5.Predictive   6.Emergency     7.Energy
 Intelligence Planning      Coordination Monitoring   Analytics      Management      Management
     |                                       |                                             |
     +----------------- sensors / actions on the simulated CITY (World) -------------------+
          roads, traffic, weather, passengers, accidents, cars, ambulances, chargers
```

Agents never call each other directly. They communicate in two ways:

* **Events (publish/subscribe).** For example, Safety publishes `road.blocked`. Route Planning then avoids that road, and Fleet re-routes the cars that were going to use it.
* **Services (request/response).** For example, Fleet calls `route.plan` (answered by Route Planning), `energy.can_serve` (Energy) and `decision.claim` (Decision-Making).

### Example of the agents working together (an accident)

1. The **World** creates an accident on a road. Nobody knows about it yet.
2. **Safety Monitoring** sees the speed on that road collapse, confirms the accident on CCTV and publishes `road.blocked` and `safety.incident_detected`.
3. **Route Planning** closes the road in its graph. **Fleet Coordination** re-routes every car whose route used it.
4. **Emergency Management** picks the closest ambulance, gets an emergency route from **Route Planning** and asks **Traffic Intelligence** for a green corridor.
5. The ambulance arrives and clears the scene. Emergency then publishes `road.reopened`, so the road is used again.
6. **Decision-Making** records the response time and the other KPIs.

### Example of conflict resolution

The Fleet agent is moving an EV to a busy area (priority 1). Meanwhile, the Energy agent sees that this EV's battery is at 20% and asks for the car (priority 3). The Decision-Making agent gives the car to Energy and logs the decision:
`CONFLICT on EV-04: EnergyManagement (CHARGE, p3) overrides FleetCoordination (REBALANCE, p1)`.
A car that is carrying a passenger is **never** taken away.

---

## Project structure

```
MultiAgent_Smart_Transport/
├── main.py                     # runs the whole multi-agent system
├── run_agent.py                # runs a single agent demo
├── agents/                     # THE 8 AGENTS (one file each)
│   ├── agent1_traffic_intelligence.py
│   ├── agent2_route_planning.py
│   ├── agent3_fleet_coordination.py
│   ├── agent4_safety_monitoring.py
│   ├── agent5_predictive_analytics.py
│   ├── agent6_emergency_management.py
│   ├── agent7_energy_management.py
│   └── agent8_decision_making.py
├── core/
│   ├── message_bus.py          # agent communication
│   ├── base_agent.py           # common agent loop: perceive -> decide -> act -> communicate
│   ├── city.py                 # road network graph + BPR travel-time model
│   ├── entities.py             # vehicles, passengers, incidents, ambulances, chargers
│   ├── world.py                # the simulated city (environment)
│   └── simulation.py           # wires the agents together, runs the loop
├── dashboard/                  # live web dashboard (standard library HTTP server + HTML canvas)
├── tests/test_agents.py        # 17 unit/integration tests
├── outputs/                    # sample results (JSON report + KPI CSV)
└── docs/dashboard_screenshot.png
```

## Sample results (`python main.py --minutes 600`, seed 42)

* About 500 passenger trips completed, 0 cancelled, with an average wait of about 2-3 minutes during the rush hours
* Accidents detected about 1-2 minutes after they happen, and an ambulance on scene about 2 minutes after detection
* The demand forecast is more accurate than the naive "same as last time" baseline (lower MAE)
* About 20 smart-charging sessions, and about 150 kg of CO2 avoided by the EVs

## Key formulas

* **BPR travel time:** `t = t_free * (1 + 0.15 * (V/C)^4) * weather_factor`
* **A\* cost:** `f(n) = g(n) + h(n)`, where `h(n) = straight-line distance / max speed`. This never overestimates, so A\* finds the optimal route.
* **Holt's forecast:** `level = a*y + (1-a)*(level + trend)`, `trend = b*(level - prev_level) + (1-b)*trend`, `forecast = level + trend`
* **Signal green split:** `green_NS = (cycle - lost_time) * V_NS / (V_NS + V_EW)`, with a minimum of 15 s per phase
* **CO2 avoided:** `EV_km * 0.075 L/km * 2.31 kg/L - EV_kWh * 0.71 kg/kWh`

## Future scope

Use real traffic data (for example from city open-data portals or the Google Maps API), replace the rule-based policy with reinforcement learning, detect accidents with YOLO on CCTV video, and use an LLM agent to answer operator questions in natural language.
