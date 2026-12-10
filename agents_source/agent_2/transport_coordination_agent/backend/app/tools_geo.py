"""External Geospatial & Live Pulse Tools: Google Maps Platform (New) + OpenStreetMap + Tavily."""

import time
from typing import Any

import httpx

from .config import settings
from .schemas import GeoPoint, OSMAuditResult

# Short TTL in-memory cache (respects Google Maps ToS: ephemeral, far under 30-day cap, zero scraping)
_GEO_CACHE: dict[str, tuple[float, Any]] = {}
_CACHE_TTL_SEC = 120.0

# Latch failed GMP request keys per skill guardrails (never auto-retry 429/403/400)
_FAILED_GMP_KEYS: set[str] = set()

_BENGALURU_CENTER = {"latitude": 12.9716, "longitude": 77.5946}

_OVERPASS_MIRRORS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]


def _cache_get(key: str) -> Any | None:
    item = _GEO_CACHE.get(key)
    if not item:
        return None
    ts, val = item
    if time.time() - ts > _CACHE_TTL_SEC:
        _GEO_CACHE.pop(key, None)
        return None
    return val


def _cache_set(key: str, val: Any) -> None:
    _GEO_CACHE[key] = (time.time(), val)


def _parse_duration_minutes(duration_str: str | None) -> int:
    if not duration_str:
        return 10
    try:
        secs = int(float(duration_str.rstrip("s")))
        return max(1, round(secs / 60))
    except ValueError:
        return 10


async def google_search_place(query: str) -> GeoPoint | None:
    """Resolve any Bengaluru location using Google Places API (New) Text Search."""
    clean_q = query.strip()
    if not clean_q:
        return None
    cache_key = f"place:{clean_q.lower()}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    if settings.google_maps_api_key and cache_key not in _FAILED_GMP_KEYS:
        headers = {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": settings.google_maps_api_key,
            "X-Goog-FieldMask": "places.id,places.displayName,places.formattedAddress,places.location",
        }
        payload = {
            "textQuery": f"{clean_q}, Bengaluru, Karnataka, India",
            "locationBias": {
                "circle": {
                    "center": _BENGALURU_CENTER,
                    "radius": 38000.0,
                }
            },
            "maxResultCount": 1,
            "regionCode": "IN",
            "languageCode": "en",
        }
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                resp = await client.post(
                    "https://places.googleapis.com/v1/places:searchText",
                    headers=headers,
                    json=payload,
                )
            if resp.status_code in (400, 403, 429):
                _FAILED_GMP_KEYS.add(cache_key)
            elif resp.status_code == 200:
                places = resp.json().get("places") or []
                if places:
                    p = places[0]
                    loc = p.get("location") or {}
                    pt = GeoPoint(
                        lat=loc.get("latitude", 12.9716),
                        lng=loc.get("longitude", 77.5946),
                        name=(p.get("displayName") or {}).get("text") or clean_q,
                        address=p.get("formattedAddress"),
                        place_id=p.get("id"),
                    )
                    _cache_set(cache_key, pt)
                    return pt
        except Exception:
            pass

    # Fallback to OpenStreetMap Nominatim if Places key throttled or offline
    try:
        async with httpx.AsyncClient(
            timeout=10.0,
            headers={"User-Agent": "NammaRelay-TransitAgent/1.0"},
        ) as client:
            resp = await client.get(
                "https://nominatim.openstreetmap.org/search",
                params={
                    "q": f"{clean_q}, Bengaluru, India",
                    "format": "json",
                    "limit": 1,
                },
            )
            if resp.status_code == 200 and resp.json():
                hit = resp.json()[0]
                pt = GeoPoint(
                    lat=float(hit["lat"]),
                    lng=float(hit["lon"]),
                    name=clean_q,
                    address=hit.get("display_name"),
                )
                _cache_set(cache_key, pt)
                return pt
    except Exception:
        pass

    return None


async def google_compute_transit_and_traffic(
    origin: GeoPoint,
    destination: GeoPoint,
) -> dict[str, Any]:
    """Call Google Routes API v2 for TRANSIT options + traffic-aware DRIVE baseline."""
    req_key = f"routes:{origin.lat:.4f},{origin.lng:.4f}->{destination.lat:.4f},{destination.lng:.4f}"
    cached = _cache_get(req_key)
    if cached is not None:
        return cached

    result: dict[str, Any] = {
        "source": "google-routes-api-v2",
        "transit_routes": [],
        "drive_duration_min": None,
        "drive_static_duration_min": None,
        "congestion_ratio": 1.35,
        "error": None,
    }

    if not settings.google_maps_api_key or req_key in _FAILED_GMP_KEYS:
        ors_key = (settings.openrouteservice_api_key or settings.openroute_api_key).strip()
        if ors_key:
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    ors_resp = await client.get(
                        "https://api.openrouteservice.org/v2/directions/driving-car",
                        params={
                            "api_key": ors_key,
                            "start": f"{origin.lng},{origin.lat}",
                            "end": f"{destination.lng},{destination.lat}",
                        },
                    )
                    if ors_resp.status_code == 200:
                        feats = ors_resp.json().get("features") or []
                        if feats:
                            summary = (feats[0].get("properties") or {}).get("summary") or {}
                            dur_min = max(1, round(float(summary.get("duration", 600)) / 60.0))
                            result["source"] = "openrouteservice-v2"
                            result["drive_duration_min"] = dur_min
                            result["drive_static_duration_min"] = max(1, round(dur_min / 1.25))
                            result["congestion_ratio"] = 1.25
                            _cache_set(req_key, result)
                            return result
            except Exception:
                pass
        result["error"] = "Google Maps API key unavailable or latched."
        return result

    origin_body = {"location": {"latLng": {"latitude": origin.lat, "longitude": origin.lng}}}
    dest_body = {"location": {"latLng": {"latitude": destination.lat, "longitude": destination.lng}}}

    transit_headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": settings.google_maps_api_key,
        "X-Goog-FieldMask": (
            "routes.duration,routes.distanceMeters,routes.polyline.encodedPolyline,"
            "routes.localizedValues,routes.legs.steps.travelMode,"
            "routes.legs.steps.distanceMeters,routes.legs.steps.staticDuration,"
            "routes.legs.steps.startLocation,routes.legs.steps.endLocation,"
            "routes.legs.steps.polyline,routes.legs.steps.transitDetails"
        ),
    }
    transit_payload = {
        "origin": origin_body,
        "destination": dest_body,
        "travelMode": "TRANSIT",
        "computeAlternativeRoutes": True,
        "transitPreferences": {
            "allowedTravelModes": ["BUS", "SUBWAY", "TRAIN", "RAIL", "LIGHT_RAIL"]
        },
        "languageCode": "en",
    }

    drive_headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": settings.google_maps_api_key,
        "X-Goog-FieldMask": "routes.duration,routes.staticDuration,routes.distanceMeters",
    }
    drive_payload = {
        "origin": origin_body,
        "destination": dest_body,
        "travelMode": "DRIVE",
        "routingPreference": "TRAFFIC_AWARE",
    }

    async with httpx.AsyncClient(timeout=14.0) as client:
        try:
            t_resp = await client.post(
                "https://routes.googleapis.com/directions/v2:computeRoutes",
                headers=transit_headers,
                json=transit_payload,
            )
            if t_resp.status_code in (400, 403, 429):
                _FAILED_GMP_KEYS.add(req_key)
                result["error"] = f"Routes API returned HTTP {t_resp.status_code}"
            elif t_resp.status_code == 200:
                raw_routes = t_resp.json().get("routes") or []
                parsed_routes = []
                for idx, route in enumerate(raw_routes[:3]):
                    steps_out = []
                    for leg in route.get("legs") or []:
                        for step in leg.get("steps") or []:
                            td = step.get("transitDetails") or {}
                            line = td.get("transitLine") or {}
                            stop_det = td.get("stopDetails") or {}
                            veh = (line.get("vehicle") or {}).get("type", "")
                            mode = step.get("travelMode", "WALK")
                            mapped_mode = "WALK"
                            if mode == "TRANSIT":
                                if veh in ("SUBWAY", "METRO_RAIL", "LIGHT_RAIL"):
                                    mapped_mode = "METRO"
                                elif veh in ("HEAVY_RAIL", "COMMUTER_TRAIN", "RAIL", "HIGH_SPEED_TRAIN"):
                                    mapped_mode = "TRAIN"
                                else:
                                    mapped_mode = "BUS"

                            s_loc = (step.get("startLocation") or {}).get("latLng") or {}
                            e_loc = (step.get("endLocation") or {}).get("latLng") or {}
                            steps_out.append(
                                {
                                    "mode": mapped_mode,
                                    "line": line.get("nameShort") or line.get("name") or ("Walk" if mapped_mode == "WALK" else mapped_mode),
                                    "agency": ((line.get("agencies") or [{}])[0]).get("name", ""),
                                    "from_stop": (stop_det.get("departureStop") or {}).get("name") or origin.name,
                                    "to_stop": (stop_det.get("arrivalStop") or {}).get("name") or destination.name,
                                    "from_lat": s_loc.get("latitude"),
                                    "from_lng": s_loc.get("longitude"),
                                    "to_lat": e_loc.get("latitude"),
                                    "to_lng": e_loc.get("longitude"),
                                    "duration_min": _parse_duration_minutes(step.get("staticDuration")),
                                    "distance_meters": step.get("distanceMeters") or 0,
                                    "polyline": (step.get("polyline") or {}).get("encodedPolyline"),
                                }
                            )
                    parsed_routes.append(
                        {
                            "route_index": idx,
                            "duration_min": _parse_duration_minutes(route.get("duration")),
                            "distance_meters": route.get("distanceMeters") or 0,
                            "polyline": (route.get("polyline") or {}).get("encodedPolyline"),
                            "steps": steps_out,
                        }
                    )
                result["transit_routes"] = parsed_routes
        except Exception as exc:  # noqa: BLE001
            result["error"] = str(exc)

        try:
            d_resp = await client.post(
                "https://routes.googleapis.com/directions/v2:computeRoutes",
                headers=drive_headers,
                json=drive_payload,
            )
            if d_resp.status_code == 200 and d_resp.json().get("routes"):
                dr = d_resp.json()["routes"][0]
                d_live = _parse_duration_minutes(dr.get("duration"))
                d_stat = max(1, _parse_duration_minutes(dr.get("staticDuration")))
                result["drive_duration_min"] = d_live
                result["drive_static_duration_min"] = d_stat
                result["congestion_ratio"] = round(max(1.0, d_live / d_stat), 2)
        except Exception:
            pass

    _cache_set(req_key, result)
    return result


async def osm_audit_station_walkability(lat: float, lng: float, hub_name: str) -> OSMAuditResult:
    """Query OpenStreetMap Overpass API around a transfer point for gates, footbridges, crossings & bus bays."""
    cache_key = f"osm:{lat:.3f},{lng:.3f}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    overpass_query = f"""
    [out:json][timeout:8];
    (
      node(around:350,{lat},{lng})["highway"="crossing"];
      node(around:350,{lat},{lng})["highway"="bus_stop"];
      node(around:350,{lat},{lng})["railway"="subway_entrance"];
      way(around:350,{lat},{lng})["highway"~"footway|pedestrian"];
      way(around:350,{lat},{lng})["bridge"="yes"]["highway"~"footway|steps"];
    );
    out tags center;
    """

    elements: list[dict[str, Any]] = []
    used_source = "osm-overpass"
    async with httpx.AsyncClient(timeout=9.0, headers={"User-Agent": "NammaRelay-TransitAgent/1.0"}) as client:
        for mirror in _OVERPASS_MIRRORS:
            try:
                resp = await client.post(mirror, data={"data": overpass_query})
                if resp.status_code == 200:
                    elements = resp.json().get("elements") or []
                    used_source = f"osm-overpass ({mirror.split('/')[2]})"
                    break
            except Exception:
                continue

    crossings = 0
    bus_stops = 0
    metro_entrances = 0
    walkways = 0
    footbridges = 0

    for el in elements:
        tags = el.get("tags") or {}
        if tags.get("highway") == "crossing":
            crossings += 1
        if tags.get("highway") == "bus_stop":
            bus_stops += 1
        if tags.get("railway") == "subway_entrance":
            metro_entrances += 1
        if tags.get("highway") in ("footway", "pedestrian", "steps"):
            walkways += 1
        if tags.get("bridge") == "yes":
            footbridges += 1

    if not elements:
        used_source = "osm-topology-fallback"
        recommended_exit = f"Use primary covered concourse / marked pedestrian exit at {hub_name}"
        safety_note = "Live OSM Overpass mirror timed out; verify skywalk signage before crossing arterial lanes."
    else:
        if footbridges > 0 or metro_entrances > 0:
            recommended_exit = f"Prefer station concourse / footbridge exit ({metro_entrances} entrances, {footbridges} FOB segments mapped)"
        else:
            recommended_exit = f"Use signalized crossing nearest {bus_stops} mapped bus stops"
        safety_note = (
            f"Mapped {walkways} pedestrian paths, {crossings} street crossings, and {bus_stops} bus bays within 350m."
        )

    audit = OSMAuditResult(
        hub_name=hub_name,
        lat=lat,
        lng=lng,
        walkways_count=walkways,
        crossings_count=crossings,
        bus_stops_count=bus_stops,
        metro_entrances_count=metro_entrances,
        recommended_exit=recommended_exit,
        safety_note=safety_note,
        source=used_source,
    )
    _cache_set(cache_key, audit)
    return audit


async def tavily_check_live_alerts(query: str) -> str:
    """Optional Tavily web lookup for real-time Bengaluru Metro/BMTC/Rail disruption news."""
    if not settings.tavily_api_key:
        return "Tavily not configured; relying on live Google Routes traffic ratio and user disruption feed."
    try:
        from tavily import TavilyClient  # noqa: PLC0415

        client = TavilyClient(api_key=settings.tavily_api_key)
        res = client.search(
            query=f"Bengaluru Namma Metro BMTC railway disruption today {query}",
            search_depth="basic",
            max_results=2,
        )
        snippets = [r.get("content", "")[:220] for r in res.get("results", [])]
        return " | ".join(snippets) if snippets else "No active web incident bulletins returned."
    except Exception as exc:  # noqa: BLE001
        return f"Tavily lookup unavailable ({exc})."
