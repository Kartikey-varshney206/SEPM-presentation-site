"""Mock data. Replace with real airway, weather and NOTAM sources later."""

AIRPORTS = {
    "BLR": {"name": "Bengaluru", "lat": 13.1979, "lon": 77.7063},
    "DEL": {"name": "Delhi", "lat": 28.5562, "lon": 77.1000},
    "BOM": {"name": "Mumbai", "lat": 19.0896, "lon": 72.8656},
    "MAA": {"name": "Chennai", "lat": 12.9941, "lon": 80.1709},
    "HYD": {"name": "Hyderabad", "lat": 17.2403, "lon": 78.4294},
    "CCU": {"name": "Kolkata", "lat": 22.6547, "lon": 88.4467},
    "COK": {"name": "Kochi", "lat": 10.1520, "lon": 76.4019},
    "AMD": {"name": "Ahmedabad", "lat": 23.0772, "lon": 72.6347},
    "GOI": {"name": "Goa", "lat": 15.3808, "lon": 73.8314},
    "DXB": {"name": "Dubai", "lat": 25.2532, "lon": 55.3657},
    "SIN": {"name": "Singapore", "lat": 1.3644, "lon": 103.9915},
}

# Airway segments. Each is stored once, as (from, to).
#   headwind_kt: headwind in the from->to direction (negative = tailwind).
#                The reverse direction automatically gets the opposite sign.
#   weather:     short description of conditions along the segment
#   closed:      True if the segment is unusable right now (mock NOTAM)
EDGES = {
    ("BLR", "HYD"): {"headwind_kt": 12, "weather": "clear", "closed": False},
    ("BLR", "MAA"): {"headwind_kt": -5, "weather": "clear", "closed": False},
    ("BLR", "COK"): {"headwind_kt": 8, "weather": "scattered showers", "closed": False},
    ("BLR", "GOI"): {"headwind_kt": 10, "weather": "clear", "closed": False},
    ("BLR", "BOM"): {"headwind_kt": 18, "weather": "clear", "closed": False},
    ("BLR", "DEL"): {"headwind_kt": 25, "weather": "airspace restriction", "closed": True,
                     "reason": "Temporary airspace restriction (mock NOTAM)"},
    ("BLR", "DXB"): {"headwind_kt": 30, "weather": "strong westerlies", "closed": False},
    ("BLR", "SIN"): {"headwind_kt": -20, "weather": "clear", "closed": False},
    ("HYD", "DEL"): {"headwind_kt": 22, "weather": "light turbulence", "closed": False},
    ("HYD", "BOM"): {"headwind_kt": 15, "weather": "clear", "closed": False},
    ("HYD", "CCU"): {"headwind_kt": -12, "weather": "clear", "closed": False},
    ("HYD", "MAA"): {"headwind_kt": -6, "weather": "clear", "closed": False},
    ("BOM", "DEL"): {"headwind_kt": 20, "weather": "clear", "closed": False},
    ("BOM", "AMD"): {"headwind_kt": 5, "weather": "clear", "closed": False},
    ("BOM", "GOI"): {"headwind_kt": 0, "weather": "monsoon cells", "closed": False},
    ("BOM", "DXB"): {"headwind_kt": 28, "weather": "strong westerlies", "closed": False},
    ("AMD", "DEL"): {"headwind_kt": 14, "weather": "clear", "closed": False},
    ("DEL", "CCU"): {"headwind_kt": -25, "weather": "clear", "closed": False},
    ("DEL", "DXB"): {"headwind_kt": 24, "weather": "clear", "closed": False},
    ("MAA", "CCU"): {"headwind_kt": -10, "weather": "clear", "closed": False},
    ("MAA", "SIN"): {"headwind_kt": -18, "weather": "clear", "closed": False},
    ("CCU", "SIN"): {"headwind_kt": -15, "weather": "clear", "closed": False},
    ("COK", "DXB"): {"headwind_kt": 26, "weather": "clear", "closed": False},
}

AIRCRAFT = {
    "A320": {"cruise_kmh": 830, "burn_kg_per_h": 2500, "overhead_fuel_kg": 900,
             "overhead_time_h": 0.4, "landing_fee_usd": 1200},
    "B737": {"cruise_kmh": 828, "burn_kg_per_h": 2400, "overhead_fuel_kg": 850,
             "overhead_time_h": 0.4, "landing_fee_usd": 1100},
    "A350": {"cruise_kmh": 910, "burn_kg_per_h": 6800, "overhead_fuel_kg": 2200,
             "overhead_time_h": 0.5, "landing_fee_usd": 3500},
}

FUEL_PRICE_USD_PER_KG = 0.85
KT_TO_KMH = 1.852
