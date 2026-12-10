"""Data classes for everything that exists in the simulated city."""
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Vehicle:
    """A ride-hailing / shuttle fleet vehicle (electric or petrol/diesel)."""
    vid: str
    kind: str                      # "EV" or "ICE"
    node: int
    state: str = "IDLE"            # IDLE, REPOSITIONING, TO_PICKUP, TO_DROPOFF,
                                   # TO_CHARGE, WAITING_CHARGE, CHARGING
    route: List[int] = field(default_factory=list)
    edge_progress: float = 0.0     # minutes already spent on the current edge
    battery_pct: float = 100.0
    battery_kwh: float = 40.0
    kwh_per_km: float = 0.16
    fuel_l_per_km: float = 0.075
    request_id: Optional[int] = None
    target_station: Optional[str] = None
    odometer_km: float = 0.0
    energy_kwh: float = 0.0
    fuel_l: float = 0.0
    trips_completed: int = 0
    reroutes: int = 0

    @property
    def is_ev(self):
        return self.kind == "EV"


@dataclass
class TripRequest:
    rid: int
    origin: int
    dest: int
    created_tick: int
    status: str = "WAITING"        # WAITING, ASSIGNED, ONBOARD, COMPLETED, CANCELLED
    vehicle_id: Optional[str] = None
    assigned_tick: Optional[int] = None
    pickup_tick: Optional[int] = None
    done_tick: Optional[int] = None


@dataclass
class Incident:
    iid: int
    road: tuple                    # undirected key (u, v) with u < v
    tick: int
    severity: int                  # 1 = minor, 2 = serious, 3 = major
    clearance_min: int
    detected_tick: Optional[int] = None
    unit_id: Optional[str] = None
    dispatch_tick: Optional[int] = None
    arrival_tick: Optional[int] = None
    cleared_tick: Optional[int] = None

    @property
    def active(self):
        return self.cleared_tick is None


@dataclass
class EmergencyUnit:
    uid: str
    base_node: int
    base_name: str
    node: int
    state: str = "IDLE"            # IDLE, EN_ROUTE, ON_SCENE, RETURNING
    route: List[int] = field(default_factory=list)
    edge_progress: float = 0.0
    incident_id: Optional[int] = None
    on_scene_until: Optional[int] = None
    odometer_km: float = 0.0
    missions: int = 0


@dataclass
class ChargingStation:
    sid: str
    node: int
    ports: int = 2
    power_kw: float = 50.0
    charging: List[str] = field(default_factory=list)
    queue: List[str] = field(default_factory=list)
    energy_delivered_kwh: float = 0.0
    cost_inr: float = 0.0
    sessions: int = 0
