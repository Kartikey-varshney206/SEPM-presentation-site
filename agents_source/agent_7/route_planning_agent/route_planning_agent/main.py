"""Command-line interface.  python main.py            -> interactive chat
                          python main.py "fastest route from Majestic to Whitefield" """
import sys
from route_agent import RoutePlanningAgent

HELP = """Examples:
  fastest route from Majestic to Whitefield
  shortest route from Jayanagar to Hebbal avoid tolls
  route from Majestic to Airport via Koramangala, Indiranagar round trip
  close Majestic to MG Road      (re-plans the last trip)
  traffic MG Road to Indiranagar 3
  reset | places | help | quit"""


def main():
    agent = RoutePlanningAgent()
    if len(sys.argv) > 1:
        print(agent.handle(" ".join(sys.argv[1:])))
        return
    print("Route Planning Agent\n" + HELP)
    while True:
        try:
            q = input("\nyou> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if q in ("quit", "exit"):
            break
        if q == "help":
            print(HELP); continue
        if q == "places":
            print(", ".join(sorted(agent.graph.nodes))); continue
        if not q:
            continue
        try:
            print(agent.handle(q))
        except ValueError as e:
            print(e)


if __name__ == "__main__":
    main()
