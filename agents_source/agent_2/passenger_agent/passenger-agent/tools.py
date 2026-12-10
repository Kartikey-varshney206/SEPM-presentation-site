"""Tools (plain Python functions). Each sub-agent gets only the tools it needs.

The Gemini SDK builds each tool's schema from the function name, type hints and
docstring, so keep the docstrings clear: the model reads them.
"""
from data import BOOKINGS, TRIPS, FAQ


# ---- Used by BookingAgent ----
def get_booking(pnr: str, passenger_name: str) -> dict:
    """Look up a booking. Requires the booking reference AND the passenger's full name for verification."""
    b = BOOKINGS.get(pnr)
    if not b or b["passenger"].lower() != passenger_name.strip().lower():
        return {"error": "No booking found for that reference and name."}
    return {"pnr": pnr, **b}


def cancel_booking(pnr: str, confirmed: bool) -> dict:
    """Cancel a booking. Only call with confirmed=True after the passenger explicitly agrees."""
    if not confirmed:
        return {"error": "Passenger has not confirmed. Ask them to confirm first."}
    if pnr not in BOOKINGS:
        return {"error": "Unknown booking."}
    BOOKINGS[pnr]["status"] = "cancelled"
    return {"result": f"Booking {pnr} cancelled."}


# ---- Used by TripStatusAgent ----
def get_trip_status(trip_id: str) -> dict:
    """Get live status (delay, platform, departure time) for a trip id such as T100."""
    return TRIPS.get(trip_id, {"error": "Unknown trip id."})


# ---- Used by PolicyFAQAgent ----
def search_faq(topic: str) -> dict:
    """Look up policy info. Topics: baggage, refund, accessibility."""
    hits = {k: v for k, v in FAQ.items() if k in topic.lower()}
    return hits or {"error": "No matching policy found."}


# ---- Used by EscalationAgent ----
def escalate_to_human(summary: str) -> dict:
    """Hand off to a human agent. Include a clear summary of the passenger's issue."""
    print(f"\n[ESCALATED TO HUMAN AGENT] {summary}\n")
    return {"result": "A human agent has been notified and will follow up."}
