"""Multi-agent design.

Main agent : PassengerAssistanceAgent  (talks to the passenger, decides who handles what)
Sub-agents : BookingAgent, TripStatusAgent, PolicyFAQAgent, EscalationAgent

The main agent has no data tools of its own. Its only tools are "delegate" functions,
one per sub-agent. Each sub-agent is a separate model call with its own instruction
and its own small set of tools.
"""
from google import genai
from google.genai import types

import tools

client = genai.Client()  # reads GEMINI_API_KEY from the environment
MODEL = "gemini-3.5-flash"  # if you get a model or quota error, try "gemini-2.5-flash"

MAIN_AGENT_NAME = "PassengerAssistanceAgent"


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
booking_agent = SubAgent(
    name="BookingAgent",
    instruction=(
        "You handle passenger bookings. You can look up a booking and cancel one.\n"
        "- Always verify with get_booking (booking reference AND passenger name) before revealing details.\n"
        "- If the reference or name is missing, say exactly what is missing; do not guess.\n"
        "- Only cancel (confirmed=True) if the request states the passenger explicitly confirmed. "
        "Otherwise reply that confirmation is required.\n"
        "- Reply briefly with the facts, including the trip_id when you find a booking."
    ),
    tool_list=[tools.get_booking, tools.cancel_booking],
)

trip_status_agent = SubAgent(
    name="TripStatusAgent",
    instruction=(
        "You report live trip status (delays, platform, departure time) using get_trip_status. "
        "Never invent times or statuses. If the trip id is missing or unknown, say so."
    ),
    tool_list=[tools.get_trip_status],
)

policy_faq_agent = SubAgent(
    name="PolicyFAQAgent",
    instruction=(
        "You answer policy questions (baggage, refunds, accessibility) using search_faq only. "
        "If no policy is found, say you don't have that information. Never invent policy."
    ),
    tool_list=[tools.search_faq],
)

escalation_agent = SubAgent(
    name="EscalationAgent",
    instruction=(
        "You hand passengers over to a human agent using escalate_to_human, with a clear summary "
        "of the issue. Then reply with a short, empathetic confirmation that a human will follow up."
    ),
    tool_list=[tools.escalate_to_human],
)


# ---------- Delegate tools (these are the main agent's only tools) ----------
def ask_booking_agent(request: str) -> str:
    """Delegate to BookingAgent for looking up or cancelling a booking. Include the booking
    reference and passenger name. Say 'the passenger has explicitly confirmed the cancellation'
    only if they actually did."""
    return booking_agent.run(request)


def ask_trip_status_agent(request: str) -> str:
    """Delegate to TripStatusAgent for delays, platform and departure time. Include the trip id."""
    return trip_status_agent.run(request)


def ask_policy_faq_agent(request: str) -> str:
    """Delegate to PolicyFAQAgent for baggage, refund and accessibility policy questions."""
    return policy_faq_agent.run(request)


def ask_escalation_agent(request: str) -> str:
    """Delegate to EscalationAgent for complaints, safety issues, or anything unresolvable.
    Include a summary of the passenger's issue."""
    return escalation_agent.run(request)


# ---------- Main agent ----------
MAIN_INSTRUCTION = """You are PassengerAssistanceAgent, the main agent of a transit support service.
You talk to the passenger and delegate work to specialist sub-agents:
- BookingAgent: look up or cancel a booking (needs booking reference + passenger name)
- TripStatusAgent: delays, platform, departure time (needs a trip id, which BookingAgent returns)
- PolicyFAQAgent: baggage, refund, accessibility policies
- EscalationAgent: complaints, safety issues, anything you cannot resolve

Rules:
- Be polite, brief and clear. Never invent bookings, times or policies; rely on the sub-agents.
- Sub-agents have no memory: include every detail they need (reference, name, trip id) in each request.
- For a delay question: ask for booking reference and name if missing, use BookingAgent to get the
  trip id, then TripStatusAgent for the status.
- Before cancelling: get the refund policy from PolicyFAQAgent, explain it, and ask the passenger to
  confirm. Only after they clearly say yes, ask BookingAgent to cancel and state that they confirmed.
- For safety issues or complaints, use EscalationAgent immediately."""

main_chat = client.chats.create(
    model=MODEL,
    config=types.GenerateContentConfig(
        system_instruction=MAIN_INSTRUCTION,
        tools=[ask_booking_agent, ask_trip_status_agent, ask_policy_faq_agent, ask_escalation_agent],
    ),
)


def handle(user_message: str) -> str:
    return main_chat.send_message(user_message).text
