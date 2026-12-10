"""Reference data for the Air Traffic Management agent.

Simplified, illustrative values for a training / simulation tool. Real operations
must use the official ICAO Doc 4444 / local ANSP manuals and certified systems.
"""

from __future__ import annotations

# Separation minima
RADAR_SEPARATION_NM_ENROUTE = 5.0      # horizontal, outside terminal area
RADAR_SEPARATION_NM_TERMINAL = 3.0     # horizontal, within TERMINAL_RADIUS_NM of the airport
TERMINAL_RADIUS_NM = 40.0
VERTICAL_SEPARATION_FT = 1000

# Aircraft performance (approximate).
#   wake: ICAO wake category  J = Super, H = Heavy, M = Medium, L = Light
AIRCRAFT_PERFORMANCE: dict[str, dict] = {
    "A388": {"name": "Airbus A380-800",        "wake": "J", "climb_fpm": 1800, "descent_fpm": 2000, "approach_kt": 145, "cruise_kt": 490, "max_crosswind_kt": 35},
    "B77W": {"name": "Boeing 777-300ER",       "wake": "H", "climb_fpm": 2000, "descent_fpm": 2200, "approach_kt": 149, "cruise_kt": 490, "max_crosswind_kt": 38},
    "B789": {"name": "Boeing 787-9",           "wake": "H", "climb_fpm": 2200, "descent_fpm": 2200, "approach_kt": 145, "cruise_kt": 488, "max_crosswind_kt": 40},
    "A333": {"name": "Airbus A330-300",        "wake": "H", "climb_fpm": 2000, "descent_fpm": 2000, "approach_kt": 140, "cruise_kt": 470, "max_crosswind_kt": 33},
    "A320": {"name": "Airbus A320",            "wake": "M", "climb_fpm": 2500, "descent_fpm": 2500, "approach_kt": 135, "cruise_kt": 450, "max_crosswind_kt": 33},
    "A21N": {"name": "Airbus A321neo",         "wake": "M", "climb_fpm": 2300, "descent_fpm": 2500, "approach_kt": 140, "cruise_kt": 450, "max_crosswind_kt": 33},
    "B738": {"name": "Boeing 737-800",         "wake": "M", "climb_fpm": 2500, "descent_fpm": 2500, "approach_kt": 145, "cruise_kt": 450, "max_crosswind_kt": 33},
    "E190": {"name": "Embraer E190",           "wake": "M", "climb_fpm": 2500, "descent_fpm": 2500, "approach_kt": 130, "cruise_kt": 430, "max_crosswind_kt": 30},
    "AT76": {"name": "ATR 72-600",             "wake": "M", "climb_fpm": 1500, "descent_fpm": 1500, "approach_kt": 115, "cruise_kt": 275, "max_crosswind_kt": 35},
    "DH8D": {"name": "Dash 8-400",             "wake": "M", "climb_fpm": 2000, "descent_fpm": 2000, "approach_kt": 125, "cruise_kt": 340, "max_crosswind_kt": 32},
    "C172": {"name": "Cessna 172",             "wake": "L", "climb_fpm": 700,  "descent_fpm": 700,  "approach_kt": 65,  "cruise_kt": 120, "max_crosswind_kt": 15},
}

# Wake-turbulence radar separation on approach, in nm: (leader, follower) -> distance.
# Pairs not listed use the normal minimum (3 nm in the terminal area).
WAKE_SEPARATION_NM: dict[tuple[str, str], float] = {
    ("J", "J"): 4, ("J", "H"): 6, ("J", "M"): 7, ("J", "L"): 8,
    ("H", "H"): 4, ("H", "M"): 5, ("H", "L"): 6,
    ("M", "L"): 5,
}
DEFAULT_APPROACH_SEPARATION_NM = 3.0

# Wind limits used for the runway check (simplified airport policy).
MAX_TAILWIND_KT = 10
CROSSWIND_CAUTION_KT = 20

SQUAWK_CODES: dict[str, str] = {
    "7700": "General emergency: give priority, offer direct routing and the most suitable runway",
    "7600": "Radio failure: expect the aircraft to follow its last clearance; keep other traffic clear",
    "7500": "Unlawful interference: follow the local security procedure; do not reveal awareness on frequency",
}

PRIORITY_RULES = """Priority order (simplified):
1. Aircraft in emergency (7700 / 7600 / 7500, MAYDAY, PAN PAN)
2. Imminent loss of separation (conflicts in under 3 minutes)
3. Other predicted conflicts
4. Wake turbulence spacing on final
5. Arrival sequencing and delay reduction
6. Efficiency (direct routings, preferred levels)
"""
