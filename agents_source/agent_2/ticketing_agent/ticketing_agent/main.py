"""Interactive CLI for the Ticketing Agent. Run: python main.py"""
from ticketing_agent import TicketingAgent


def main() -> None:
    agent = TicketingAgent()
    print("Ticketing Agent ready. Type 'quit' to exit.")
    print("Example: search from Central to Airport")
    while True:
        try:
            text = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if text.lower() in {"quit", "exit"}:
            break
        if text:
            print(agent.handle(text))


if __name__ == "__main__":
    main()
