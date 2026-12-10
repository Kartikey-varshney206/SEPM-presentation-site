"""
Run the demo of ONE agent on its own.

    python run_agent.py 1        (or: python run_agent.py traffic)
    python run_agent.py all      (runs all 8 demos one after another)

    1 traffic     Traffic Intelligence Agent
    2 route       Route Planning Agent
    3 fleet       Fleet Coordination Agent
    4 safety      Safety Monitoring Agent
    5 predictive  Predictive Analytics Agent
    6 emergency   Emergency Management Agent
    7 energy      Energy Management Agent
    8 decision    Decision-Making Agent
"""
import importlib
import sys

AGENTS = [
    ("1", "traffic", "agents.agent1_traffic_intelligence", "Traffic Intelligence Agent"),
    ("2", "route", "agents.agent2_route_planning", "Route Planning Agent"),
    ("3", "fleet", "agents.agent3_fleet_coordination", "Fleet Coordination Agent"),
    ("4", "safety", "agents.agent4_safety_monitoring", "Safety Monitoring Agent"),
    ("5", "predictive", "agents.agent5_predictive_analytics", "Predictive Analytics Agent"),
    ("6", "emergency", "agents.agent6_emergency_management", "Emergency Management Agent"),
    ("7", "energy", "agents.agent7_energy_management", "Energy Management Agent"),
    ("8", "decision", "agents.agent8_decision_making", "Decision-Making Agent"),
]


def run(entry):
    num, _, module, title = entry
    print("\n" + "#" * 90 + f"\n#  AGENT {num}: {title}\n" + "#" * 90)
    importlib.import_module(module).demo()


def main():
    choice = sys.argv[1].lower() if len(sys.argv) > 1 else ""
    if choice == "all":
        for entry in AGENTS:
            run(entry)
        return
    for entry in AGENTS:
        if choice in (entry[0], entry[1]):
            run(entry)
            return
    print(__doc__)


if __name__ == "__main__":
    main()
