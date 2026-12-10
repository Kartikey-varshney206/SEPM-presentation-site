"""Data models for the public transportation ticketing agent."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class BookingStatus(str, Enum):
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"


@dataclass(frozen=True)
class Route:
    route_id: str
    origin: str
    destination: str
    mode: str  # bus / metro / train
    departure: datetime
    base_fare: float
    capacity: int


@dataclass
class Booking:
    booking_id: str
    route_id: str
    passenger: str
    seats: int
    total_fare: float
    status: BookingStatus = BookingStatus.CONFIRMED
    created_at: datetime = field(default_factory=datetime.now)
