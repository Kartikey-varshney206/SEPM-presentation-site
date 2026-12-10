"""Ticketing Agent: handles automated ticket booking for public transport."""
from __future__ import annotations

import itertools
import re
from datetime import datetime, timedelta

from .models import Booking, BookingStatus, Route

# Fare multipliers per passenger category.
DISCOUNTS = {"adult": 1.0, "student": 0.5, "senior": 0.6}
MAX_SEATS_PER_BOOKING = 6


class TicketingError(Exception):
    """Raised for any invalid booking operation."""


class TicketingAgent:
    def __init__(self, routes: list[Route] | None = None):
        self._routes: dict[str, Route] = {}
        self._bookings: dict[str, Booking] = {}
        self._counter = itertools.count(1)
        for r in routes or default_routes():
            self._routes[r.route_id] = r

    # ---- queries -------------------------------------------------------
    def search_routes(self, origin: str, destination: str) -> list[Route]:
        o, d = origin.strip().lower(), destination.strip().lower()
        found = [
            r for r in self._routes.values()
            if r.origin.lower() == o and r.destination.lower() == d
        ]
        return sorted(found, key=lambda r: r.departure)

    def seats_available(self, route_id: str) -> int:
        route = self._get_route(route_id)
        booked = sum(
            b.seats for b in self._bookings.values()
            if b.route_id == route_id and b.status is BookingStatus.CONFIRMED
        )
        return route.capacity - booked

    def quote(self, route_id: str, seats: int = 1, category: str = "adult") -> float:
        route = self._get_route(route_id)
        self._validate_seats(seats)
        if category not in DISCOUNTS:
            raise TicketingError(f"Unknown passenger category: {category!r}")
        return round(route.base_fare * DISCOUNTS[category] * seats, 2)

    # ---- actions -------------------------------------------------------
    def book(self, route_id: str, passenger: str, seats: int = 1,
             category: str = "adult") -> Booking:
        if not passenger or not passenger.strip():
            raise TicketingError("Passenger name is required.")
        total = self.quote(route_id, seats, category)
        if seats > self.seats_available(route_id):
            raise TicketingError(
                f"Only {self.seats_available(route_id)} seat(s) left on {route_id}.")
        booking = Booking(
            booking_id=f"BK{next(self._counter):05d}",
            route_id=route_id,
            passenger=passenger.strip(),
            seats=seats,
            total_fare=total,
        )
        self._bookings[booking.booking_id] = booking
        return booking

    def cancel(self, booking_id: str) -> float:
        """Cancel a booking and return the refund amount."""
        booking = self._bookings.get(booking_id)
        if booking is None:
            raise TicketingError(f"No such booking: {booking_id}")
        if booking.status is BookingStatus.CANCELLED:
            raise TicketingError("Booking already cancelled.")
        route = self._get_route(booking.route_id)
        hours_left = (route.departure - datetime.now()).total_seconds() / 3600
        if hours_left <= 0:
            raise TicketingError("Cannot cancel after departure.")
        booking.status = BookingStatus.CANCELLED
        rate = 1.0 if hours_left >= 24 else 0.5
        return round(booking.total_fare * rate, 2)

    def get_booking(self, booking_id: str) -> Booking:
        try:
            return self._bookings[booking_id]
        except KeyError:
            raise TicketingError(f"No such booking: {booking_id}") from None

    # ---- natural-language entry point ---------------------------------
    def handle(self, text: str) -> str:
        """Tiny rule-based intent parser so the agent can be driven by text."""
        t = text.strip()
        low = t.lower()
        try:
            if low.startswith("cancel"):
                m = re.search(r"(BK\d+)", t, re.I)
                if not m:
                    return "Please give a booking id, e.g. 'cancel BK00001'."
                refund = self.cancel(m.group(1).upper())
                return f"Cancelled {m.group(1).upper()}. Refund: {refund:.2f}"
            if low.startswith("book"):
                m = re.search(
                    r"book\s+(\d+)?\s*(?:ticket|tickets|seat|seats)?\s*(?:for\s+(\w+)\s+)?"
                    r"from\s+(.+?)\s+to\s+(.+?)(?:\s+as\s+(\w+))?$", t, re.I)
                if not m:
                    return "Try: 'book 2 tickets for Asha from Central to Airport'."
                seats = int(m.group(1) or 1)
                name = m.group(2) or "Guest"
                category = (m.group(5) or "adult").lower()
                options = self.search_routes(m.group(3), m.group(4))
                if not options:
                    return "No routes found for that trip."
                b = self.book(options[0].route_id, name, seats, category)
                return (f"Booked {b.booking_id}: {b.seats} seat(s) on "
                        f"{b.route_id} for {b.passenger}. Fare {b.total_fare:.2f}")
            m = re.match(r"(?:search|routes)\s+from\s+(.+?)\s+to\s+(.+)$", t, re.I)
            if m:
                rs = self.search_routes(m.group(1), m.group(2))
                if not rs:
                    return "No routes found."
                return "\n".join(
                    f"{r.route_id} {r.mode} {r.departure:%H:%M} "
                    f"fare {r.base_fare:.2f} seats {self.seats_available(r.route_id)}"
                    for r in rs)
            return ("I can: 'search from X to Y', 'book N tickets for NAME "
                    "from X to Y [as student|senior]', 'cancel BKxxxxx'.")
        except TicketingError as e:
            return f"Sorry: {e}"

    # ---- helpers -------------------------------------------------------
    def _get_route(self, route_id: str) -> Route:
        try:
            return self._routes[route_id]
        except KeyError:
            raise TicketingError(f"Unknown route: {route_id}") from None

    @staticmethod
    def _validate_seats(seats: int) -> None:
        if not isinstance(seats, int) or seats < 1:
            raise TicketingError("Seats must be a positive integer.")
        if seats > MAX_SEATS_PER_BOOKING:
            raise TicketingError(f"Max {MAX_SEATS_PER_BOOKING} seats per booking.")


def default_routes() -> list[Route]:
    base = datetime.now().replace(minute=0, second=0, microsecond=0)
    return [
        Route("R100", "Central", "Airport", "bus", base + timedelta(hours=30), 80.0, 40),
        Route("R101", "Central", "Airport", "metro", base + timedelta(hours=48), 120.0, 100),
        Route("R200", "Central", "Harbor", "train", base + timedelta(hours=6), 45.0, 3),
    ]
