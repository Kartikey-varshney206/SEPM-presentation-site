"""
Ship Navigation Agent - AI Agents in Shipping and Maritime
Agent cycle: PERCEIVE (locations, route data, weather) -> REASON (route, distance, ETA, risks)
             -> ACT (recommendations, warnings, answers)

Global postal-code lookup uses Zippopotam.us when internet is available.
Road routing uses the public OSRM demo service.
Maritime distance uses a great-circle estimate only; it is NOT a navigable sea route.
No API keys or third-party Python packages are required.

Run:   python ship_navigation_agent.py
Demo:  python ship_navigation_agent.py --demo

Examples:
  route 10001 US to 94105 US
  ship route 018956 SG to 3011 NL
  locate SW1A 1AA GB
  weather 10001 US
  help
"""
import json
import math
import re
import sys
import urllib.parse
import urllib.request
import urllib.error
from dataclasses import dataclass
from datetime import datetime, timedelta

POSTAL_API = "https://api.zippopotam.us"
OSRM_API = "https://router.project-osrm.org/route/v1/driving"
USER_AGENT = "ShipNavigationAgent/1.0 (educational prototype)"

# Small offline examples. Live lookup is attempted first.
SAMPLE_POSTCODES = {
    ("US", "10001"): ("New York", "New York", 40.7506, -73.9972),
    ("US", "94105"): ("San Francisco", "California", 37.7898, -122.3942),
    ("US", "90210"): ("Beverly Hills", "California", 34.0901, -118.4065),
    ("GB", "SW1A 1AA"): ("London", "England", 51.5014, -0.1419),
    ("IN", "560001"): ("Bengaluru", "Karnataka", 12.9767, 77.5713),
    ("IN", "400001"): ("Mumbai", "Maharashtra", 18.9388, 72.8354),
    ("SG", "018956"): ("Singapore", "Singapore", 1.2838, 103.8513),
    ("NL", "3011"): ("Rotterdam", "South Holland", 51.9225, 4.4792),
    ("AU", "2000"): ("Sydney", "New South Wales", -33.8688, 151.2093),
    ("CA", "M5H"): ("Toronto", "Ontario", 43.6490, -79.3800),
}

PORTS = {
    "Shanghai": (31.23, 121.49), "Singapore": (1.26, 103.84),
    "Colombo": (6.95, 79.84), "Mumbai": (18.95, 72.95),
    "Chennai": (13.10, 80.30), "Dubai": (25.01, 55.06),
    "Suez": (29.97, 32.55), "Rotterdam": (51.95, 4.14),
    "Los Angeles": (33.74, -118.27), "New York": (40.68, -74.04),
    "Hamburg": (53.55, 9.99), "Hong Kong": (22.31, 114.17),
}


# ---------- Helpers ----------
def http_json(url, timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def haversine_km(a, b):
    """Great-circle distance in kilometres; ignores roads, land, canals and hazards."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = (math.sin((lat2-lat1)/2)**2
         + math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2)
    return 6371.0088 * 2 * math.asin(math.sqrt(h))


def resolve_postcode(postcode, country):
    """Resolve a postal code using the live global postal API, then sample fallback."""
    country = country.upper().strip()
    postcode = postcode.strip()
    try:
        url = f"{POSTAL_API}/{urllib.parse.quote(country)}/{urllib.parse.quote(postcode)}"
        data = http_json(url)
        place = data["places"][0]
        return Location(
            query=postcode,
            label=f'{place["place name"]}, {place.get("state", "")}, {data["country"]}'.strip(", "),
            country=country, postal_code=data.get("post code", postcode),
            lat=float(place["latitude"]), lon=float(place["longitude"]),
            source="Zippopotam.us live lookup"
        )
    except Exception:
        sample = SAMPLE_POSTCODES.get((country, postcode.upper()))
        if sample:
            city, region, lat, lon = sample
            return Location(postcode, f"{city}, {region}, {country}", country,
                            postcode, lat, lon, "built-in sample data")
        raise ValueError(
            f"Postal code {postcode!r} could not be resolved for {country}. "
            "Check the country code (ISO-2), spelling and internet connection."
        )


def road_route(origin, destination):
    """Get a road route from OSRM. Public demo server is for testing only."""
    coords = f"{origin.lon},{origin.lat};{destination.lon},{destination.lat}"
    url = f"{OSRM_API}/{coords}?overview=false&steps=false"
    data = http_json(url, timeout=20)
    if data.get("code") != "Ok" or not data.get("routes"):
        raise ValueError("No road route found by OSRM.")
    route = data["routes"][0]
    return {
        "distance_km": route["distance"] / 1000,
        "duration_hours": route["duration"] / 3600,
        "provider": "OSRM public demo",
        "note": "Car-oriented road route. Truck restrictions, tolls, traffic and border rules are not guaranteed."
    }


def weather_lookup(location):
    """Fetch current weather from Open-Meteo for the resolved coordinate."""
    query = urllib.parse.urlencode({
        "latitude": location.lat, "longitude": location.lon,
        "current": "temperature_2m,wind_speed_10m,wind_direction_10m,precipitation"
    })
    data = http_json("https://api.open-meteo.com/v1/forecast?" + query)
    return data.get("current", {})


# ---------- Data model ----------
@dataclass
class Location:
    query: str
    label: str
    country: str
    postal_code: str
    lat: float
    lon: float
    source: str


@dataclass
class Journey:
    origin: Location
    destination: Location
    mode: str
    distance_km: float
    duration_hours: float
    provider: str
    note: str
    created_at: datetime


# ---------- Agent ----------
class ShipNavigationAgent:
    """
    Lightweight agent with a PERCEIVE -> REASON -> ACT cycle.
    It supports global postal-code resolution, road route lookup, indicative
    maritime distance estimates, weather lookup and a natural-language CLI.
    """

    def __init__(self):
        self.journeys = []
        self.alerts = []

    # PERCEIVE: resolve postal codes and obtain routing/weather observations
    def perceive_location(self, postcode, country):
        return resolve_postcode(postcode, country)

    def perceive_route(self, origin, destination, mode):
        if mode == "land":
            data = road_route(origin, destination)
            return Journey(origin, destination, mode, data["distance_km"],
                           data["duration_hours"], data["provider"], data["note"],
                           datetime.now())
        if mode == "sea":
            # This is deliberately not called a sea route: it is a straight-line estimate.
            km = haversine_km((origin.lat, origin.lon), (destination.lat, destination.lon))
            return Journey(origin, destination, mode, km, 0.0,
                           "Great-circle calculation",
                           "NOT a navigable sea route. Does not account for coastlines, canals, charts, "
                           "depth, draft, currents, weather, traffic separation schemes or hazards.",
                           datetime.now())
        raise ValueError("Mode must be 'land' or 'sea'.")

    # REASON: estimate travel time and identify limitations
    def reason(self, journey, speed_kmh=None):
        if journey.mode == "sea":
            speed = speed_kmh or 25.0  # illustrative vessel speed, not a forecast
            hours = journey.distance_km / speed
            return {
                "eta_hours": hours,
                "eta": datetime.now() + timedelta(hours=hours),
                "assumption": f"Illustrative speed of {speed:g} km/h; not a voyage ETA.",
                "risk": "HIGH: straight-line distance is not a navigable passage plan."
            }
        return {
            "eta_hours": journey.duration_hours,
            "eta": datetime.now() + timedelta(hours=journey.duration_hours),
            "assumption": "Provider travel-time estimate; actual conditions may differ.",
            "risk": "Road routing may omit vehicle-specific restrictions and live disruptions."
        }

    # ACT: save the result and present an actionable report
    def plan(self, from_code, from_country, to_code, to_country, mode):
        origin = self.perceive_location(from_code, from_country)
        destination = self.perceive_location(to_code, to_country)
        journey = self.perceive_route(origin, destination, mode)
        assessment = self.reason(journey)
        self.journeys.append(journey)
        return self.format_journey(journey, assessment)

    def format_journey(self, j, assessment):
        eta = assessment["eta"].strftime("%d-%b-%Y %H:%M")
        return "\n".join([
            f"MODE       : {j.mode.upper()}",
            f"ORIGIN     : {j.origin.label}",
            f"DESTINATION: {j.destination.label}",
            f"FROM CODE  : {j.origin.postal_code} ({j.origin.country})",
            f"TO CODE    : {j.destination.postal_code} ({j.destination.country})",
            f"DISTANCE   : {j.distance_km:,.1f} km",
            f"ETA        : {eta}",
            f"ETA BASIS  : {assessment['assumption']}",
            f"PROVIDER   : {j.provider}",
            f"LIMITATION : {j.note}",
            f"RISK       : {assessment['risk']}",
        ])

    def locate(self, postcode, country):
        loc = self.perceive_location(postcode, country)
        return "\n".join([
            f"POSTAL CODE: {loc.postal_code} ({loc.country})",
            f"LOCATION   : {loc.label}",
            f"COORDINATES: {loc.lat:.5f}, {loc.lon:.5f}",
            f"DATA SOURCE: {loc.source}",
        ])

    def weather(self, postcode, country):
        loc = self.perceive_location(postcode, country)
        current = weather_lookup(loc)
        if not current:
            return "Weather provider returned no current conditions."
        return "\n".join([
            f"WEATHER AT : {loc.label}",
            f"TEMPERATURE: {current.get('temperature_2m', 'n/a')} °C",
            f"WIND SPEED : {current.get('wind_speed_10m', 'n/a')} km/h",
            f"WIND DIR   : {current.get('wind_direction_10m', 'n/a')}°",
            f"RAIN       : {current.get('precipitation', 'n/a')} mm",
            "NOTE       : Point forecast only; not a marine weather-routing product."
        ])

    # Natural-language / command interface
    def ask(self, text):
        t = text.strip()
        low = t.lower()

        if low in ("help", "?"):
            return self.help_text()

        if low in ("list", "history", "journeys"):
            if not self.journeys:
                return "No journeys planned yet."
            rows = ["#  MODE  ORIGIN -> DESTINATION                         DISTANCE"]
            for i, j in enumerate(self.journeys, 1):
                rows.append(f"{i:<3}{j.mode:<6}{j.origin.label} -> {j.destination.label}  {j.distance_km:,.1f} km")
            return "\n".join(rows)

        if low.startswith("locate "):
            args = re.match(r"locate\s+(.+?)\s+([A-Za-z]{2})$", t, re.I)
            if not args:
                return "Use: locate <postal code> <country ISO-2>, e.g. locate 10001 US"
            return self.locate(args.group(1), args.group(2))

        if low.startswith("weather "):
            args = re.match(r"weather\s+(.+?)\s+([A-Za-z]{2})$", t, re.I)
            if not args:
                return "Use: weather <postal code> <country ISO-2>, e.g. weather 10001 US"
            return self.weather(args.group(1), args.group(2))

        route = re.match(
            r"(?:ship\s+)?route\s+(.+?)\s+([A-Za-z]{2})\s+to\s+(.+?)\s+([A-Za-z]{2})(?:\s+(land|sea))?$",
            t, re.I
        )
        if route:
            a, ac, b, bc, mode = route.groups()
            mode = (mode or ("sea" if low.startswith("ship ") else "land")).lower()
            return self.plan(a, ac, b, bc, mode)

        # Friendly natural-language pattern: "from ZIP,CC to ZIP,CC by ship"
        natural = re.search(
            r"from\s+([A-Za-z0-9 -]+?)\s*,\s*([A-Za-z]{2})\s+to\s+"
            r"([A-Za-z0-9 -]+?)\s*,\s*([A-Za-z]{2})", t, re.I
        )
        if natural:
            a, ac, b, bc = natural.groups()
            mode = "sea" if re.search(r"\b(ship|sea|vessel|maritime)\b", low) else "land"
            return self.plan(a.strip(), ac, b.strip(), bc, mode)

        return "I did not understand that request.\n" + self.help_text()

    @staticmethod
    def help_text():
        return """Commands:
  locate <postal code> <country>             Resolve a global postal code
  route <origin code> <CC> to <dest code> <CC> [land|sea]
  ship route <origin code> <CC> to <dest code> <CC>
  weather <postal code> <country>            Current point weather
  list                                        Show planned journeys
  help                                        Show commands
  exit                                        Quit

Examples:
  locate 10001 US
  route 10001 US to 94105 US land
  ship route 018956 SG to 3011 NL
  route 560001 IN to 400001 IN land
  weather 10001 US

Country must be an ISO-3166 alpha-2 code (US, IN, GB, SG, NL, etc.).
Postal code coverage depends on the external postal provider. A country is
required because postal codes are not globally unique."""

    def demo(self):
        print("=== Ship Navigation Agent Demo ===")
        print("\n[1] Resolve a global postal code")
        print(self.locate("10001", "US"))
        print("\n[2] Plan a road route (uses live OSRM when available)")
        try:
            print(self.plan("10001", "US", "94105", "US", "land"))
        except Exception as exc:
            print("Road provider unavailable:", exc)
        print("\n[3] Estimate a maritime distance (not a navigable route)")
        print(self.plan("018956", "SG", "3011", "NL", "sea"))


def main():
    agent = ShipNavigationAgent()
    print("=== Ship Navigation Agent ===")
    print("Global postal-code lookup | Road routing | Maritime distance estimate")
    print("Type 'help' for commands. Data from external services may be unavailable.")
    if "--demo" in sys.argv:
        try:
            agent.demo()
        except Exception as exc:
            print("Demo warning:", exc)
        return
    while True:
        try:
            query = input("\nNavigation Agent> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break
        if query.lower() in ("exit", "quit"):
            print("Goodbye.")
            break
        if not query:
            continue
        try:
            print(agent.ask(query))
        except (ValueError, urllib.error.URLError, TimeoutError, KeyError) as exc:
            print(f"ERROR: {exc}")
        except Exception as exc:
            print(f"Unexpected error: {type(exc).__name__}: {exc}")


if __name__ == "__main__":
    main()
