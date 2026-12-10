"""Registry of all 8 Transport AI Agent domains and 66 subagents."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

ROOT_DIR = Path(__file__).resolve().parent.parent
AGENTS_SRC = ROOT_DIR / "agents_source"


def _exists(rel_path: str | None) -> bool:
    if not rel_path:
        return False
    return (AGENTS_SRC / rel_path).exists()


def _karnataka_stops() -> List[str]:
    kt_dir = AGENTS_SRC / "agent_2" / "public_transport_route_agent" / "karnataka-transit-agent"
    if not kt_dir.exists():
        return ["Kengeri", "Jayanagar", "Majestic (Kempegowda)"]
    import sys
    added = str(kt_dir) not in sys.path
    if added:
        sys.path.insert(0, str(kt_dir))
    try:
        from app.storage.transit_db import transit_db
        stops = sorted(transit_db.network.get("stops", {}).keys())
        return stops or ["Kengeri", "Jayanagar", "Majestic (Kempegowda)"]
    except Exception:
        return ["Kengeri", "Jayanagar", "Majestic (Kempegowda)"]
    finally:
        if added and str(kt_dir) in sys.path:
            sys.path.remove(str(kt_dir))
        for m in list(sys.modules):
            if m == "app" or m.startswith("app."):
                sys.modules.pop(m, None)


CATEGORIES: List[Dict[str, Any]] = [
    {
        "id": "cat-1",
        "number": 1,
        "title": "AI Agents in Road Transportation",
        "short_title": "Road Transport",
        "subtitle": "Built 10 standalone Python agents covering sense-plan-act self-driving, adaptive 4-way signal control, Dijkstra routing, crash/fatigue detection, and emergency dispatch.",
        "icon": "car",
        "accent": "#ea580c",
        "expected_count": 10,
    },
    {
        "id": "cat-2",
        "number": 2,
        "title": "AI Agents in Public Transportation",
        "short_title": "Public Transit",
        "subtitle": "All 7 Public Transit agents complete: Bus Scheduling, ML Demand Forecaster, NLP Ticketing, Multi-Agent Assistant, Karnataka Transit Route Optimizer, OpenCV Crowd Twin, and Bus-Rail-Metro Coordinator.",
        "icon": "bus",
        "accent": "#ea580c",
        "expected_count": 7,
    },
    {
        "id": "cat-3",
        "number": 3,
        "title": "AI Agents in Railway Transportation",
        "short_title": "Railways",
        "subtitle": "Built 7 railway simulation agents for conflict-free train timetabling, track defect inspection, predictive asset maintenance, collision avoidance, signals, crowds, and regenerative braking.",
        "icon": "train",
        "accent": "#ea580c",
        "expected_count": 7,
    },
    {
        "id": "cat-4",
        "number": 4,
        "title": "AI Agents in Aviation",
        "short_title": "Aviation",
        "subtitle": "Built tail/crew flight schedulers, a Dijkstra airway optimizer, an ATC conflict & wake-spacing simulator, an ML component failure predictor, and an airport threat screener.",
        "icon": "plane",
        "accent": "#ea580c",
        "expected_count": 7,
    },
    {
        "id": "cat-5",
        "number": 5,
        "title": "AI Agents in Shipping and Maritime Transport",
        "short_title": "Maritime",
        "subtitle": "Built a global sea/road router, a 3D container stowage planner, a port berth/crane scheduler, an ISO-6346 container tracker, a safety notebook, and DP fuel/weather optimizers.",
        "icon": "ship",
        "accent": "#ea580c",
        "expected_count": 7,
    },
    {
        "id": "cat-6",
        "number": 6,
        "title": "AI Agents in Logistics and Supply Chain",
        "short_title": "Logistics",
        "subtitle": "Built an end-to-end 10-agent supply-chain pipeline with Matplotlib visualizations covering demand, inventory, sourcing, freight, parcel tracking, warehouse slotting, and last-mile routing.",
        "icon": "package",
        "accent": "#ea580c",
        "expected_count": 10,
    },
    {
        "id": "cat-7",
        "number": 7,
        "title": "Advanced Agentic AI Systems for Transport",
        "short_title": "Agentic Systems",
        "subtitle": "All 8 collaborating Smart City agents complete: Traffic Intelligence, A* Route Planning, Fleet Coordination, Safety Monitoring, Holt's Predictive Analytics, Emergency Dispatch, EV Energy Management, and Decision-Making.",
        "icon": "cpu",
        "accent": "#ea580c",
        "expected_count": 8,
    },
    {
        "id": "cat-8",
        "number": 8,
        "title": "Potential Student Project Ideas (CSE-AIML)",
        "short_title": "Student Projects",
        "subtitle": "Built 10 CSE-AIML prototypes demonstrating YOLO traffic signals, CNN crash & track defect detection, EAR drowsiness alerts, Q-learning bus headways, IoT health, and BFS delivery robots.",
        "icon": "graduation-cap",
        "accent": "#ea580c",
        "expected_count": 10,
    },
]


def _road_agent(num: int, slug: str, name: str, fn: str, folder: str) -> Dict[str, Any]:
    rel_dir = f"agent_1/agents/{folder}"
    return {
        "id": f"1-{num}",
        "category_id": "cat-1",
        "number": num,
        "name": name,
        "function": fn,
        "tech": "Python 3 (Stdlib)",
        "source_dir": rel_dir,
        "entry_file": f"{rel_dir}/agent.py",
        "zip_file": "agent 1/road_transport_ai_agents.zip",
        "is_bundled": True,
        "runner": "python_script",
        "presets": [{"label": "Run Simulation Demo", "mode": "demo"}],
    }


def _rail_agent(num: int, name: str, fn: str, filename: str) -> Dict[str, Any]:
    return {
        "id": f"3-{num}",
        "category_id": "cat-3",
        "number": num,
        "name": name,
        "function": fn,
        "tech": "Python 3 (Stdlib)",
        "source_dir": "agent_3",
        "entry_file": f"agent_3/{filename}",
        "zip_file": "agent 3/railway_ai_agents 7.zip",
        "is_bundled": True,
        "runner": "python_script",
        "presets": [{"label": "Run Railway Simulation", "mode": "demo"}],
    }


def _logistics_agent(num: int, name: str, fn: str, key: str, filename: str) -> Dict[str, Any]:
    return {
        "id": f"6-{num}",
        "category_id": "cat-6",
        "number": num,
        "name": name,
        "function": fn,
        "tech": "Python 3 + Matplotlib",
        "source_dir": "agent_6/AI_Agents_in_Logistics_and_Supply_Chain",
        "entry_file": f"agent_6/AI_Agents_in_Logistics_and_Supply_Chain/{filename}",
        "zip_file": "agent 6.zip",
        "is_bundled": True,
        "runner": "agent6_module",
        "module_key": key,
        "presets": [{"label": "Run Agent & Generate Chart", "mode": "demo"}]
        + ([{"label": "Run Full 10-Agent Pipeline", "mode": "pipeline"}] if key == "delivery" else []),
    }


def _student_agent(num: int, name: str, tech: str, filename: str) -> Dict[str, Any]:
    return {
        "id": f"8-{num}",
        "category_id": "cat-8",
        "number": num,
        "name": name,
        "function": f"Student Project Prototype ({tech})",
        "tech": tech,
        "source_dir": "agent_8",
        "entry_file": f"agent_8/{filename}",
        "zip_file": "agent 8.zip",
        "is_bundled": True,
        "runner": "python_script",
        "presets": [{"label": "Run Prototype Demo", "mode": "demo"}],
    }


def _agentic_agent(num: int, name: str, fn: str, tech: str, filename: str) -> Dict[str, Any]:
    alt_urls = {
        2: ("/apps/route-planning/", "Original Route Map Website"),
        6: ("/apps/emergency-system/", "Original Emergency System Website"),
    }
    item = {
        "id": f"7-{num}",
        "category_id": "cat-7",
        "number": num,
        "name": name,
        "function": fn,
        "tech": tech,
        "source_dir": "agent_7/multiagent_smart_transport/MultiAgent_Smart_Transport",
        "entry_file": f"agent_7/multiagent_smart_transport/MultiAgent_Smart_Transport/agents/{filename}",
        "zip_file": "MultiAgent_Smart_Transport.zip",
        "is_bundled": True,
        "runner": "multiagent_transport",
        "agent_index": num,
        "embed_url": "/apps/multiagent-transport/",
        "embed_title": "Multi-Agent Smart City Website",
        "presets": [
            {"label": f"Run Agent {num} Demo", "mode": "demo"},
            {"label": "Run Full 8-Agent City Sim", "mode": "full"},
            {"label": "Run 17 Unit Tests", "mode": "test"},
        ],
    }
    if num in alt_urls:
        item["alt_website_url"] = alt_urls[num][0]
        item["alt_website_title"] = alt_urls[num][1]
    return item


def _pending_agent(cat_num: int, num: int, name: str, fn: str) -> Dict[str, Any]:
    return {
        "id": f"{cat_num}-{num}",
        "category_id": f"cat-{cat_num}",
        "number": num,
        "name": name,
        "function": fn,
        "tech": "Awaiting ZIP Upload",
        "source_dir": None,
        "entry_file": None,
        "runner": "pending",
        "presets": [],
    }


RAW_SUBAGENTS: List[Dict[str, Any]] = [
    # --- Category 1: Road Transportation (10/10) ---
    _road_agent(1, "autonomous-driving", "Autonomous Driving Agent", "Controls self-driving vehicles", "01_autonomous_driving"),
    _road_agent(2, "traffic-management", "Traffic Management Agent", "Controls traffic signals", "02_traffic_management"),
    _road_agent(3, "route-optimization", "Route Optimization Agent", "Finds shortest and fastest routes", "03_route_optimization"),
    _road_agent(4, "smart-parking", "Smart Parking Agent", "Identifies available parking spaces", "04_smart_parking"),
    _road_agent(5, "accident-detection", "Accident Detection Agent", "Detects road accidents", "05_accident_detection"),
    _road_agent(6, "driver-monitoring", "Driver Monitoring Agent", "Monitors driver fatigue and distraction", "06_driver_monitoring"),
    _road_agent(7, "fleet-management", "Fleet Management Agent", "Tracks and manages vehicle fleets", "07_fleet_management"),
    _road_agent(8, "road-safety", "Road Safety Agent", "Identifies dangerous road conditions", "08_road_safety"),
    _road_agent(9, "vehicle-maintenance", "Vehicle Maintenance Agent", "Predicts vehicle failures", "09_vehicle_maintenance"),
    _road_agent(10, "emergency-response", "Emergency Response Agent", "Coordinates emergency vehicles", "10_emergency_response"),

    # --- Category 2: Public Transportation (4/7, 3 pending) ---
    {
        "id": "2-1",
        "category_id": "cat-2",
        "number": 1,
        "name": "Bus Scheduling Agent",
        "function": "Optimizes bus schedules",
        "tech": "Python + Interactive HTML Prototype",
        "source_dir": "agent_2/bus_scheduling_agent/bus-scheduling-agent",
        "entry_file": "agent_2/bus_scheduling_agent/bus-scheduling-agent/bus_scheduling_agent.py",
        "zip_file": "agent 2/bus-scheduling-agent.zip",
        "runner": "python_script",
        "embed_url": "/apps/bus-prototype/",
        "embed_title": "Live Bus Dispatch Prototype",
        "presets": [{"label": "Run Schedule & Bunching Demo", "mode": "demo"}],
    },
    {
        "id": "2-2",
        "category_id": "cat-2",
        "number": 2,
        "name": "Passenger Demand Prediction Agent",
        "function": "Predicts passenger demand",
        "tech": "scikit-learn, pandas, joblib, matplotlib",
        "source_dir": "agent_2/passenger_demand_agent/passenger_demand_agent",
        "entry_file": "agent_2/passenger_demand_agent/passenger_demand_agent/predict.py",
        "zip_file": "agent 2/passenger_demand_agent.zip",
        "runner": "passenger_demand",
        "presets": [
            {"label": "Forecast Next 24h (All Routes)", "mode": "predict", "params": {"horizon": 24, "route": ""}},
            {"label": "Forecast 12h (R1 Downtown Express)", "mode": "predict", "params": {"horizon": 12, "route": "R1_Downtown_Express"}},
            {"label": "Run Unit Tests", "mode": "test"},
        ],
        "fields": [
            {"name": "horizon", "label": "Horizon (hours)", "type": "number", "default": 24, "min": 1, "max": 72},
            {"name": "route", "label": "Route ID (optional)", "type": "select", "default": "", "options": ["", "R1_Downtown_Express", "R2_University_Loop", "R3_Airport_Shuttle", "R4_Suburban_Connector"]},
        ],
    },
    {
        "id": "2-3",
        "category_id": "cat-2",
        "number": 3,
        "name": "Ticketing Agent",
        "function": "Handles automated ticket booking",
        "tech": "Python 3 NLP CLI + Unittest",
        "source_dir": "agent_2/ticketing_agent/ticketing_agent",
        "entry_file": "agent_2/ticketing_agent/ticketing_agent/main.py",
        "zip_file": "agent 2/Ticketing_Agent.zip",
        "runner": "ticketing_cli",
        "query_placeholder": "e.g. search from Central to Airport | book 2 tickets for Asha from Central to Airport as student",
        "presets": [
            {"label": "Run Automated Booking Demo", "mode": "demo"},
            {"label": "Run Unit Tests", "mode": "test"},
        ],
    },
    {
        "id": "2-4",
        "category_id": "cat-2",
        "number": 4,
        "name": "Passenger Information Agent",
        "function": "Provides real-time arrival information",
        "tech": "Multi-Agent (Google GenAI / Local Tools)",
        "source_dir": "agent_2/passenger_agent/passenger-agent",
        "entry_file": "agent_2/passenger_agent/passenger-agent/main.py",
        "zip_file": "agent 2/passenger-agent.zip",
        "runner": "passenger_info",
        "supports_gemini": True,
        "query_placeholder": "e.g. What is the status of trip T100? | Check booking PNR123 for Asha Rao | What is the baggage policy?",
        "presets": [
            {"label": "Trip Status (T100)", "mode": "query", "query": "What is the status of trip T100?"},
            {"label": "Verify Booking (PNR123)", "mode": "query", "query": "Check booking PNR123 for Asha Rao"},
            {"label": "Baggage Policy FAQ", "mode": "query", "query": "What is the baggage allowance?"},
        ],
    },
    {
        "id": "2-5",
        "category_id": "cat-2",
        "number": 5,
        "name": "Public Transport Route Agent",
        "function": "Optimizes bus and metro routes",
        "tech": "FastAPI + Namma Metro/BMTC/KSRTC/BRTS Planner + Interactive UI",
        "source_dir": "agent_2/public_transport_route_agent/karnataka-transit-agent",
        "entry_file": "agent_2/public_transport_route_agent/karnataka-transit-agent/run_cli.py",
        "zip_file": "karnataka-transit-agent.zip",
        "runner": "public_transport_route",
        "embed_url": "/apps/public-transport-route/",
        "embed_title": "Karnataka Transit Interactive Planner",
        "query_placeholder": "e.g. give the metro routes from kengeri to jayanagar in bangalore",
        "presets": [
            {"label": "Find Routes: Kengeri -> Jayanagar", "mode": "journey", "params": {"origin": "Kengeri", "destination": "Jayanagar", "mode": "all"}},
            {"label": "6-Step Corridor Optimization (500D + Metro)", "mode": "optimize", "params": {"origin": "Kengeri", "destination": "Jayanagar", "mode": "all"}},
            {"label": "Intercity: Bengaluru -> Mysuru", "mode": "journey", "params": {"origin": "Majestic (Kempegowda)", "destination": "Mysuru", "mode": "all"}},
            {"label": "Run Pytest Suite", "mode": "test"},
        ],
        "fields": [
            {"name": "origin", "label": "Origin Stop / City", "type": "select", "default": "Kengeri", "options": _karnataka_stops()},
            {"name": "destination", "label": "Destination Stop / City", "type": "select", "default": "Jayanagar", "options": _karnataka_stops()},
            {"name": "mode", "label": "Mode Filter", "type": "select", "default": "all", "options": ["all", "metro", "bus"]},
        ],
    },
    {
        "id": "2-6",
        "category_id": "cat-2",
        "number": 6,
        "name": "Crowd Management Agent",
        "function": "Monitors passenger density",
        "tech": "HTML5 Canvas + FastAPI + scikit-learn + OpenCV + SQLite",
        "source_dir": "agent_2/crowd_management_agent",
        "entry_file": "agent_2/crowd_management_agent/main.py",
        "zip_file": "agent 2/crowd-management-agent.zip",
        "runner": "crowd_management",
        "embed_url": "/apps/crowd-management/",
        "embed_title": "Live Digital Twin & Vision Control Room",
        "presets": [
            {"label": "Simulate: Train Delay Surge", "mode": "scenario", "params": {"scenario": "train_delay", "steps": 8}},
            {"label": "Simulate: Stadium Exit Rush", "mode": "scenario", "params": {"scenario": "stadium_rush", "steps": 8}},
            {"label": "Simulate: Gate Bypass Evacuation", "mode": "scenario", "params": {"scenario": "gate_evacuation", "steps": 8}},
            {"label": "Run Unit Tests", "mode": "test"},
        ],
        "fields": [
            {
                "name": "scenario",
                "label": "Hub Scenario",
                "type": "select",
                "default": "train_delay",
                "options": ["normal_peak", "train_delay", "stadium_rush", "gate_evacuation"],
            },
            {"name": "steps", "label": "Sim Horizon (min)", "type": "number", "default": 8, "min": 3, "max": 20},
        ],
    },
    {
        "id": "2-7",
        "category_id": "cat-2",
        "number": 7,
        "name": "Transport Coordination Agent",
        "function": "Coordinates buses, trains and metro",
        "tech": "Next.js 15 + FastAPI SSE + LangGraph + NIM / OpenRouter + Chroma RAG + OSM",
        "source_dir": "agent_2/transport_coordination_agent",
        "entry_file": "agent_2/transport_coordination_agent/backend/app/main.py",
        "zip_file": "NammaRelay_SEPM.zip",
        "runner": "transport_coordination",
        "embed_url": "/apps/transport-coordination/",
        "embed_title": "NammaRelay — Bengaluru Multi-Modal Coordination Website",
        "presets": [
            {
                "label": "Rail Delay: KSR -> Whitefield",
                "mode": "coordinate",
                "params": {
                    "origin": "KSR Bengaluru Railway Station",
                    "destination": "Whitefield Metro Station",
                    "disruption": "Incoming train delayed 20 minutes before interchange",
                    "role": "commuter",
                },
            },
            {
                "label": "Dispatcher HITL: SMVT -> Electronic City",
                "mode": "coordinate",
                "params": {
                    "origin": "SMVT Baiyappanahalli Terminal",
                    "destination": "Electronic City",
                    "disruption": "Evening monsoon traffic congestion and bus bunching",
                    "role": "dispatcher",
                },
            },
            {"label": "Run NammaRelay Eval Suite", "mode": "evals"},
            {"label": "Run Unit Tests (Pytest)", "mode": "test"},
        ],
        "fields": [
            {"name": "origin", "label": "Origin Station / Hub", "type": "text", "default": "KSR Bengaluru Railway Station"},
            {"name": "destination", "label": "Destination Hub", "type": "text", "default": "Whitefield Metro Station"},
            {"name": "disruption", "label": "Disruption Signal", "type": "text", "default": "Incoming train delayed 20 minutes before interchange"},
            {"name": "role", "label": "Persona Role", "type": "select", "default": "commuter", "options": ["commuter", "dispatcher"]},
        ],
    },

    # --- Category 3: Railway Transportation (7/7) ---
    _rail_agent(1, "Train Scheduling Agent", "Optimizes train schedules", "1_train_scheduling_agent.py"),
    _rail_agent(2, "Railway Track Inspection Agent", "Detects track defects", "2_railway_track_inspection_agent.py"),
    _rail_agent(3, "Predictive Maintenance Agent", "Predicts equipment failures", "3_predictive_maintenance_agent.py"),
    _rail_agent(4, "Train Collision Prevention Agent", "Supports collision avoidance", "4_train_collision_prevention_agent.py"),
    _rail_agent(5, "Railway Signal Management Agent", "Monitors railway signals", "5_railway_signal_management_agent.py"),
    _rail_agent(6, "Passenger Management Agent", "Manages station crowds", "6_passenger_management_agent.py"),
    _rail_agent(7, "Train Energy Optimization Agent", "Reduces energy consumption", "7_train_energy_optimization_agent.py"),

    # --- Category 4: Aviation (5/7, 2 pending) ---
    {
        "id": "4-1",
        "category_id": "cat-4",
        "number": 1,
        "name": "Flight Scheduling Agent",
        "function": "Optimizes flight schedules",
        "tech": "Python 3.10+ (Stdlib)",
        "source_dir": "agent_4/flight_scheduling_agent/flight_scheduling_agent",
        "entry_file": "agent_4/flight_scheduling_agent/flight_scheduling_agent/flight_scheduling_agent.py",
        "zip_file": "agent 4/flight_scheduling_agent.zip",
        "runner": "flight_scheduling",
        "presets": [
            {"label": "Run Schedule & Disruption Recovery", "mode": "demo"},
            {"label": "Run Constraint Verification Tests", "mode": "test"},
        ],
    },
    {
        "id": "4-2",
        "category_id": "cat-4",
        "number": 2,
        "name": "Air Traffic Management Agent",
        "function": "Supports air traffic coordination",
        "tech": "Streamlit + Altair Radar + Conflict & Wake Sequencer",
        "source_dir": "agent_4/air_traffic_management",
        "entry_file": "agent_4/air_traffic_management/atc_agent.py",
        "zip_file": "agent 4/Air-Traffic-Management-Agent.zip",
        "runner": "air_traffic",
        "embed_url": "/apps/air-traffic/",
        "embed_title": "Air Traffic Management Website",
        "presets": [
            {"label": "Converging Traffic (En-route Conflict)", "mode": "scenario", "params": {"scenario": "converging_traffic.json"}},
            {"label": "Arrival Rush (Runway & Wake Spacing)", "mode": "scenario", "params": {"scenario": "arrival_rush.json"}},
            {"label": "Storm & Medical Emergency", "mode": "scenario", "params": {"scenario": "storm_emergency.json"}},
        ],
        "fields": [
            {
                "name": "scenario",
                "label": "Sector Scenario",
                "type": "select",
                "default": "converging_traffic.json",
                "options": ["converging_traffic.json", "arrival_rush.json", "storm_emergency.json"],
            },
            {"name": "lookahead_min", "label": "Lookahead (min)", "type": "number", "default": 10, "min": 3, "max": 20},
        ],
    },
    {
        "id": "4-3",
        "category_id": "cat-4",
        "number": 3,
        "name": "Aircraft Maintenance Agent",
        "function": "Predicts aircraft component failures",
        "tech": "scikit-learn Gradient Boosting + RUL + Work Orders",
        "source_dir": "agent_4/aircraft_maintenance_agent/aircraft_maintenance_agent",
        "entry_file": "agent_4/aircraft_maintenance_agent/aircraft_maintenance_agent/main.py",
        "zip_file": "agent 4/aircraft_maintenance_agent_llm.zip",
        "runner": "aircraft_maintenance",
        "presets": [
            {"label": "Scan Fleet & Generate Risk Charts", "mode": "scan"},
            {"label": "Replay Unit Lifecycle (U0001)", "mode": "replay", "params": {"unit_id": "U0001"}},
            {"label": "Read Shift Briefing", "mode": "briefing"},
            {"label": "Run Unit Tests", "mode": "test"},
        ],
        "fields": [
            {"name": "unit_id", "label": "Unit ID (for Replay/Query)", "type": "select", "default": "U0001", "options": ["U0001", "U0002", "U0003", "U0004", "U0005"]},
        ],
    },
    _pending_agent(4, 4, "Baggage Tracking Agent", "Tracks passenger luggage"),
    {
        "id": "4-5",
        "category_id": "cat-4",
        "number": 5,
        "name": "Flight Route Optimization Agent",
        "function": "Optimizes flight paths",
        "tech": "Multi-Agent Dijkstra (GenAI / Local Tools)",
        "source_dir": "agent_4/flight_route_optimizer/flight-route-optimizer",
        "entry_file": "agent_4/flight_route_optimizer/flight-route-optimizer/main.py",
        "zip_file": "agent 4/flight-route-optimizer.zip",
        "runner": "flight_route",
        "supports_gemini": True,
        "query_placeholder": "e.g. Find the lowest fuel route from BLR to DEL on an A320",
        "presets": [
            {"label": "Optimize BLR -> DEL (Fuel)", "mode": "query", "query": "Optimize route from BLR to DEL for fuel using A320"},
            {"label": "Compare Objectives BLR -> DXB", "mode": "compare", "params": {"origin": "BLR", "destination": "DXB", "aircraft": "A320"}},
            {"label": "List Airports & Airspace", "mode": "airports"},
        ],
        "fields": [
            {"name": "origin", "label": "Origin Airport", "type": "select", "default": "BLR", "options": ["BLR", "BOM", "DEL", "HYD", "MAA", "CCU", "COK", "AMD", "GOI", "DXB", "SIN"]},
            {"name": "destination", "label": "Destination Airport", "type": "select", "default": "DEL", "options": ["DEL", "BOM", "BLR", "HYD", "MAA", "CCU", "COK", "AMD", "GOI", "DXB", "SIN"]},
            {"name": "objective", "label": "Objective", "type": "select", "default": "fuel", "options": ["fuel", "time", "distance", "cost"]},
            {"name": "aircraft", "label": "Aircraft", "type": "select", "default": "A320", "options": ["A320", "B737", "A350"]},
        ],
    },
    _pending_agent(4, 6, "Passenger Assistance Agent", "Provides passenger support"),
    {
        "id": "4-7",
        "category_id": "cat-4",
        "number": 7,
        "name": "Airport Security Agent",
        "function": "Identifies security threats",
        "tech": "Streamlit Security Screener + Threat DB + X-Ray Sample",
        "source_dir": "agent_4/airport_security_agent",
        "entry_file": "agent_4/airport_security_agent/agent.py",
        "zip_file": "agent 4/Airport-Security-Agent.zip",
        "runner": "airport_security",
        "embed_url": "/apps/airport-security/",
        "embed_title": "Airport Security Screening Website",
        "query_placeholder": "Optional custom bag items or officer report (e.g. 500 ml bottle, pocket knife, 27000 mAh power bank)",
        "presets": [
            {"label": "Screen: Suspicious Bag + X-Ray", "mode": "suspicious"},
            {"label": "Screen: Unattended Bag Incident", "mode": "unattended"},
            {"label": "Screen: Routine Traveller", "mode": "routine"},
        ],
    },

    # --- Category 5: Shipping & Maritime Transport (7/7) ---
    {
        "id": "5-1",
        "category_id": "cat-5",
        "number": 1,
        "name": "Ship Navigation Agent",
        "function": "Supports intelligent navigation",
        "tech": "Python 3 (Stdlib + OSRM/Geo)",
        "source_dir": "agent_5/ship_navigation_agent",
        "entry_file": "agent_5/ship_navigation_agent/ship_navigation_agent.py",
        "zip_file": "agent5/ship-navigation-agent.zip",
        "runner": "ship_nav",
        "query_placeholder": "e.g. ship route 018956 SG to 3011 NL | locate 10001 US | route 560001 IN to 400001 IN land",
        "presets": [
            {"label": "Run Maritime Distance Demo", "mode": "demo"},
            {"label": "SG (018956) -> NL (3011) Sea Route", "mode": "query", "query": "ship route 018956 SG to 3011 NL"},
        ],
    },
    {
        "id": "5-2",
        "category_id": "cat-5",
        "number": 2,
        "name": "Cargo Management Agent",
        "function": "Optimizes cargo loading",
        "tech": "Python 3 (3D Stowage & CoG)",
        "source_dir": "agent_5/cargo_management_agent",
        "entry_file": "agent_5/cargo_management_agent/cargo_management_agent.py",
        "zip_file": "agent5/cargo-management-agent-code-only.zip",
        "runner": "python_demo_flag",
        "presets": [{"label": "Run 3D Container Loading Plan", "mode": "demo"}],
    },
    {
        "id": "5-3",
        "category_id": "cat-5",
        "number": 3,
        "name": "Port Management Agent",
        "function": "Manages port operations",
        "tech": "Python 3 (Berth & Crane Scheduler)",
        "source_dir": "agent_5/port_management_agent",
        "entry_file": "agent_5/port_management_agent/port_management_agent.py",
        "zip_file": "agent5/port-management-agent.zip",
        "runner": "python_demo_flag",
        "presets": [{"label": "Run Port Berth Allocation Plan", "mode": "demo"}],
    },
    {
        "id": "5-4",
        "category_id": "cat-5",
        "number": 4,
        "name": "Container Tracking Agent",
        "function": "Tracks shipping containers",
        "tech": "Python 3 (BIC ISO-6346 + Simulation)",
        "source_dir": "agent_5/container_tracking_agent",
        "entry_file": "agent_5/container_tracking_agent/container_tracking_agent.py",
        "zip_file": "agent5/container_tracking_agent.zip",
        "runner": "container_track",
        "query_placeholder": "e.g. list | alerts | next 48 | where is MSCU1234567",
        "presets": [
            {"label": "Run Full Voyage Simulation", "mode": "demo"},
            {"label": "List Containers", "mode": "query", "query": "list"},
            {"label": "Check Active Alerts", "mode": "query", "query": "alerts"},
        ],
    },
    {
        "id": "5-5",
        "category_id": "cat-5",
        "number": 5,
        "name": "Maritime Safety Agent",
        "function": "Detects maritime risks",
        "tech": "Jupyter Notebook (Python)",
        "source_dir": "agent_5/maritime_safety_agent",
        "entry_file": "agent_5/maritime_safety_agent/maritime_safety_agent.ipynb",
        "zip_file": "agent5/maritime_safety_agent.zip",
        "runner": "maritime_notebook",
        "presets": [
            {"label": "Scenario: Calm Sea", "mode": "calm"},
            {"label": "Scenario: Dangerous Storm & Risks", "mode": "dangerous"},
        ],
        "fields": [
            {"name": "wave_height_m", "label": "Wave Height (m)", "type": "number", "default": 3.0},
            {"name": "wind_speed_kn", "label": "Wind Speed (kn)", "type": "number", "default": 20},
            {"name": "engine_temp_c", "label": "Engine Temp (C)", "type": "number", "default": 90},
            {"name": "bilge_water_cm", "label": "Bilge Water (cm)", "type": "number", "default": 5},
        ],
    },
    {
        "id": "5-6",
        "category_id": "cat-5",
        "number": 6,
        "name": "Fuel Optimization Agent",
        "function": "Reduces ship fuel consumption",
        "tech": "Python 3 (Dynamic Programming)",
        "source_dir": "agent_5/ship_fuel_agent/fuel_agent",
        "entry_file": "agent_5/ship_fuel_agent/fuel_agent/main.py",
        "zip_file": "agent5/ship_fuel_agent (2).zip",
        "runner": "ship_fuel",
        "presets": [
            {"label": "Run Voyage Speed Plan (ETA 180h)", "mode": "demo", "params": {"eta": 180}},
            {"label": "Slow Steaming Plan (ETA 210h)", "mode": "demo", "params": {"eta": 210}},
            {"label": "Run Unit Tests", "mode": "test"},
        ],
        "fields": [
            {"name": "eta", "label": "Target ETA (hours)", "type": "number", "default": 180, "min": 120, "max": 300},
        ],
    },
    {
        "id": "5-7",
        "category_id": "cat-5",
        "number": 7,
        "name": "Weather Prediction Agent",
        "function": "Predicts weather-related risks",
        "tech": "Python 3 (Open-Meteo / Synthetic Storm)",
        "source_dir": "agent_5/weather_prediction_agent/weather_agent",
        "entry_file": "agent_5/weather_prediction_agent/weather_agent/agent.py",
        "zip_file": "agent5/weather_prediction_agent.zip",
        "runner": "ship_weather",
        "presets": [
            {"label": "Run Synthetic Storm Demo", "mode": "demo", "params": {"speed": 14}},
            {"label": "Run Live Open-Meteo Forecast", "mode": "live", "params": {"speed": 14}},
            {"label": "Run Unit Tests", "mode": "test"},
        ],
        "fields": [
            {"name": "speed", "label": "Vessel Speed (kn)", "type": "number", "default": 14, "min": 5, "max": 30},
        ],
    },

    # --- Category 6: Logistics and Supply Chain (10/10) ---
    _logistics_agent(1, "Delivery Optimization Agent", "Optimizes delivery schedules", "delivery", "delivery_optimization_agent.py"),
    _logistics_agent(2, "Warehouse Management Agent", "Manages warehouse operations", "warehouse", "warehouse_management_agent.py"),
    _logistics_agent(3, "Last-Mile Delivery Agent", "Optimizes final delivery", "last_mile", "last_mile_delivery_agent.py"),
    _logistics_agent(4, "Inventory Management Agent", "Predicts inventory requirements", "inventory", "inventory_management_agent.py"),
    _logistics_agent(5, "Demand Forecasting Agent", "Predicts transportation demand", "demand", "demand_forecasting_agent.py"),
    _logistics_agent(6, "Freight Management Agent", "Manages freight movement", "freight", "freight_management_agent.py"),
    _logistics_agent(7, "Supply Chain Coordination Agent", "Coordinates suppliers and transporters", "supply_chain", "supply_chain_coordination_agent.py"),
    _logistics_agent(8, "Package Tracking Agent", "Tracks parcels", "package_tracking", "package_tracking_agent.py"),
    _logistics_agent(9, "Fuel Cost Optimization Agent", "Reduces transportation costs", "fuel_cost", "fuel_cost_optimization_agent.py"),
    _logistics_agent(10, "Vehicle Allocation Agent", "Allocates vehicles based on demand", "vehicle_allocation", "vehicle_allocation_agent.py"),

    # --- Category 7: Advanced Agentic AI Systems (8/8 via MultiAgent_Smart_Transport.zip) ---
    _agentic_agent(1, "Traffic Intelligence Agent", "Analyzes traffic conditions", "EMA Sensor Fusion + Webster Adaptive Signals", "agent1_traffic_intelligence.py"),
    _agentic_agent(2, "Route Planning Agent", "Calculates optimal routes", "A* Search + BPR Congestion + Emergency Mode", "agent2_route_planning.py"),
    _agentic_agent(3, "Fleet Coordination Agent", "Coordinates multiple vehicles", "Greedy Cost Matching + Rebalancing + Re-routing", "agent3_fleet_coordination.py"),
    _agentic_agent(4, "Safety Monitoring Agent", "Monitors safety risks", "EMA Incident Detection + CCTV + Risk Scoring", "agent4_safety_monitoring.py"),
    _agentic_agent(5, "Predictive Analytics Agent", "Predicts future demand", "Holt's Linear Exponential Smoothing + Surge Alerts", "agent5_predictive_analytics.py"),
    _agentic_agent(6, "Emergency Management Agent", "Coordinates emergency response", "Severity Queue + Nearest Ambulance + Green Corridor", "agent6_emergency_management.py"),
    _agentic_agent(7, "Energy Management Agent", "Optimizes fuel and EV charging", "Smart Charging + Time-of-Day Tariff + CO2 Ledger", "agent7_energy_management.py"),
    _agentic_agent(8, "Decision-Making Agent", "Coordinates decisions among agents", "Priority Resource Claims + Adaptive City Policy", "agent8_decision_making.py"),

    # --- Category 8: Potential Student Project Ideas (CSE-AIML) (10/10) ---
    _student_agent(1, "AI-Based Smart Traffic Management", "Python, OpenCV, YOLO", "1_ai_based_smart_traffic_management.py"),
    _student_agent(2, "Intelligent Accident Detection", "CNN, Computer Vision", "2_intelligent_accident_detection.py"),
    _student_agent(3, "AI-Based Driver Drowsiness Detection", "OpenCV, Deep Learning", "3_ai_driver_drowsiness_detection.py"),
    _student_agent(4, "Smart Bus Scheduling Agent", "Python, Reinforcement Learning", "4_smart_bus_scheduling_agent.py"),
    _student_agent(5, "Predictive Vehicle Maintenance", "ML, IoT", "5_predictive_vehicle_maintenance.py"),
    _student_agent(6, "AI-Based Fleet Optimization", "Python, OR-Tools", "6_ai_based_fleet_optimization.py"),
    _student_agent(7, "Autonomous Delivery Robot", "ROS, Computer Vision", "7_autonomous_delivery_robot.py"),
    _student_agent(8, "Smart Parking Management", "YOLO, IoT", "8_smart_parking_management.py"),
    _student_agent(9, "AI-Based Railway Track Defect Detection", "CNN, Computer Vision", "9_ai_based_railway_track_defect_detection.py"),
    _student_agent(10, "Multi-Agent Smart City Transportation", "LLM, Multi-Agent Framework", "10_multi_agent_smart_city_transportation.py"),
]


def get_subagents() -> List[Dict[str, Any]]:
    """Return enriched subagent list with live availability check."""
    items: List[Dict[str, Any]] = []
    for item in RAW_SUBAGENTS:
        entry = dict(item)
        available = entry["runner"] != "pending" and _exists(entry["entry_file"])
        entry["status"] = "available" if available else "pending"
        items.append(entry)
    return items


def get_subagent(agent_id: str) -> Dict[str, Any] | None:
    for item in get_subagents():
        if item["id"] == agent_id:
            return item
    return None
