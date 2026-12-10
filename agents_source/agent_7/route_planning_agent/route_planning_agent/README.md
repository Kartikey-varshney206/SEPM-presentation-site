# Route Planning Agent

An intelligent agent that calculates optimal routes on a city road network (sample: Bengaluru).

## Features
- **A\*** and **Dijkstra** search (A* uses admissible haversine heuristics)
- Optimise for **fastest** (traffic-aware ETA) or **shortest** distance
- **Avoid tolls** / avoid places, multi-stop trips (exact TSP up to 7 stops, nearest-neighbour + 2-opt beyond), round trips
- **Natural-language** requests with fuzzy place matching
- **Dynamic re-planning**: close roads or add traffic and the agent re-plans automatically
- CLI + web map UI (pure Python standard library, no installs)

## Agent loop
Perceive (parse request / events) -> Plan (A*, TSP) -> Act (explain route) -> Adapt (re-plan on closures/traffic)

## Run
    python main.py                      # interactive chat
    python main.py "fastest route from Majestic to Whitefield via Koramangala avoid tolls"
    python server.py                    # web UI at http://localhost:8000
    python -m unittest discover tests   # tests

## Structure
    route_agent/graph.py       road network, haversine, fuzzy node lookup
    route_agent/algorithms.py  Dijkstra / A*
    route_agent/planner.py     multi-stop TSP
    route_agent/agent.py       NL parsing, planning, events, re-planning
    data/city_graph.json       map data (add your own nodes/edges)
    web/index.html             map UI
