# Passenger Assistance Agent (multi-agent)

A terminal-based multi-agent system for passenger support, built on Gemini's free tier.

## Agents

| Role | Name | Responsibility | Tools |
|------|------|----------------|-------|
| Main agent | **PassengerAssistanceAgent** | Talks to the passenger, decides which sub-agent to call, enforces the confirm-before-cancel rule | delegate functions only |
| Sub-agent | **BookingAgent** | Verify and look up a booking; cancel after confirmation | `get_booking`, `cancel_booking` |
| Sub-agent | **TripStatusAgent** | Delays, platform, departure time | `get_trip_status` |
| Sub-agent | **PolicyFAQAgent** | Baggage, refund, accessibility policies | `search_faq` |
| Sub-agent | **EscalationAgent** | Hand off complaints and safety issues to a human | `escalate_to_human` |

## How it works

The main agent has no data tools. Its tools are four "delegate" functions
(`ask_booking_agent`, `ask_trip_status_agent`, `ask_policy_faq_agent`, `ask_escalation_agent`).
When the model calls one, the request goes to that sub-agent, which is a separate model call
with its own instruction and its own small tool set. The sub-agent's reply goes back to the
main agent, which writes the final answer to the passenger. Delegations are printed to the
terminal as `[PassengerAssistanceAgent -> BookingAgent] ...` so you can see the routing.

## Setup (Windows PowerShell)

```powershell
cd passenger-agent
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
| `tools.py` | The tool functions used by the sub-agents |
| `data.py` | Mock bookings, trips and FAQ |

## Test conversations

1. "Is my train delayed? Booking PNR123, name Asha Rao." (Booking -> TripStatus)
2. "What's the baggage limit?" (PolicyFAQ)
3. "Cancel my booking PNR456, I'm Ravi Kumar." (PolicyFAQ, asks you to confirm, then Booking)
4. "Is my booking PNR123 delayed?" (should ask for your name first)
5. "The driver was rude and I felt unsafe." (Escalation)

## Troubleshooting

- **Model not found / not on free tier:** change `MODEL` in `agents.py` (e.g. `gemini-2.5-flash`).
- **429 / quota errors:** free-tier rate limit. This design makes several model calls per message,
  so wait a minute and retry.
- **Privacy:** keep using mock data; free-tier content may be used to improve Google products.
