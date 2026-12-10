"""Accurate Main Function and Input -> Processing -> Output workflows derived from the uploaded agent code."""
from __future__ import annotations

from typing import Dict, Any

AGENT_DOCS: Dict[str, Dict[str, Any]] = {
    # --- Category 1: Road Transportation ---
    "1-1": {
        "summary": "Reads what the car senses (speed, obstacles, lane position, traffic lights) and decides throttle, brake and steering every step, always choosing the safest action first.",
        "inputs": [
            "Current speed (m/s)",
            "Distance to the obstacle ahead (m)",
            "Offset from lane centre (m)",
            "Traffic light colour and distance",
            "Speed limit (m/s)",
        ],
        "processing": [
            "Emergency brake if an obstacle is inside stopping distance",
            "Stop for a red or yellow light within braking zone",
            "Keep a 2-second safe gap to the car ahead",
            "Steer proportionally back to the lane centre",
            "Accelerate smoothly up to the speed limit",
        ],
        "outputs": [
            "Throttle, brake and steering values",
            "The exact reason for the decision",
        ],
    },
    "1-2": {
        "summary": "Monitors vehicle queue lengths and emergency vehicles on each intersection approach to dynamically compute green light durations and full signal phase timelines.",
        "inputs": [
            "Approach names (North, South, East, West)",
            "Vehicle queue count per approach",
            "Emergency vehicle presence flag",
            "Min/max green bounds & cycle budget (120s)",
        ],
        "processing": [
            "Override immediately with max green if an emergency vehicle is approaching",
            "Sort non-emergency approaches by queue length descending",
            "Allocate green share proportional to queue demand within min/max limits",
            "Append yellow transition phase between green intervals",
        ],
        "outputs": [
            "Ordered (approach, green_seconds) plan",
            "Timestamped signal state timeline (GREEN / YELLOW)",
        ],
    },
    "1-3": {
        "summary": "Builds a weighted road network graph with distance, speed limit, and live congestion levels, then finds either the shortest or fastest route using Dijkstra's algorithm.",
        "inputs": [
            "Road graph nodes, distances (km) & speed limits (km/h)",
            "Live congestion factor (0.0 to 1.0) per road segment",
            "Origin node, destination node & routing mode (fastest / shortest)",
        ],
        "processing": [
            "Compute effective travel time slowed by congestion factor",
            "Run Dijkstra priority-queue shortest-path search",
            "Re-evaluate routes dynamically when congestion updates",
        ],
        "outputs": [
            "Optimal node-by-node path",
            "Total distance (km) and estimated travel time",
        ],
    },
    "1-4": {
        "summary": "Tracks real-time parking slot occupancy across multiple lots, expires timed reservations automatically, and recommends or holds the best available spot by price and availability.",
        "inputs": [
            "Parking lot definitions (location, slot count, hourly price)",
            "Real-time sensor updates (occupied / free)",
            "Maximum price filter and hold duration",
        ],
        "processing": [
            "Expire any held reservations whose hold timestamp has passed",
            "Count free slots per lot and filter by max price",
            "Rank candidate lots by lowest price and availability",
            "Lock a chosen slot as reserved with an expiry timer",
        ],
        "outputs": [
            "Per-lot free slot counts",
            "Recommended lot, slot ID, and reservation confirmation",
        ],
    },
    "1-5": {
        "summary": "Continuously inspects a sliding time window of vehicle accelerometer and speed readings along with airbag and rollover triggers to detect crashes and classify severity.",
        "inputs": [
            "Timestamped accelerometer magnitude (g)",
            "Vehicle speed (km/h) stream",
            "Airbag deployment & rollover sensor flags",
        ],
        "processing": [
            "Maintain a 2-second sliding sample window",
            "Compute peak g-force and sudden speed drop across the window",
            "Score impact (>=4g), speed drop (>=30 km/h), airbag & rollover signals",
            "Classify severity as MINOR, MAJOR, or CRITICAL when score >= 2",
        ],
        "outputs": [
            "Accident detection event with severity & peak g",
            "Recommended emergency notification or driver check action",
        ],
    },
    "1-6": {
        "summary": "Evaluates driver eye-closure ratio (PERCLOS), yawn frequency, head yaw angle, and phone usage over a rolling window to catch fatigue and distraction early.",
        "inputs": [
            "Eye Aspect Ratio (EAR) per frame",
            "Mouth opening ratio (yawn indicator)",
            "Head yaw angle (degrees off road)",
            "Phone-in-hand detection boolean",
        ],
        "processing": [
            "Track eye closure percentage over a 60s rolling window (PERCLOS)",
            "Count distinct yawn events when mouth ratio exceeds 0.6",
            "Measure continuous off-road gaze duration beyond yaw threshold",
            "Trigger immediate distraction flag when phone use is detected",
        ],
        "outputs": [
            "Real-time fatigue and distraction alert messages",
            "PERCLOS percentage and yawn/gaze warnings",
        ],
    },
    "1-7": {
        "summary": "Registers fleet vehicles with GPS coordinates and fuel levels, updates odometer distances via Haversine math, and dispatches the nearest eligible vehicle to each job.",
        "inputs": [
            "Vehicle IDs, (lat, lon) coordinates & fuel %",
            "Live position and fuel updates",
            "Pickup job ID, coordinates & minimum fuel requirement",
        ],
        "processing": [
            "Accumulate distance travelled using Haversine great-circle formula",
            "Filter idle vehicles meeting minimum fuel threshold",
            "Select the closest eligible vehicle to the pickup coordinates",
            "Mark assigned vehicle busy and attach active job ID",
        ],
        "outputs": [
            "Dispatched vehicle ID and distance to pickup (km)",
            "Fleet-wide status, fuel, and odometer summary",
        ],
    },
    "1-8": {
        "summary": "Scores road segment hazard levels from surface condition, weather, curvature, visibility, lighting, and historical incidents to recommend safe reduced speeds.",
        "inputs": [
            "Road segment speed limit & curvature (0 to 1)",
            "Surface type (dry, wet, gravel, icy) & weather",
            "Visibility (m), lighting flag, potholes & past accidents",
        ],
        "processing": [
            "Sum weighted penalties for surface, weather, curvature & visibility",
            "Add risk points for pothole density, lighting, and crash history",
            "Classify overall risk into LOW, MODERATE, HIGH, or SEVERE",
            "Scale speed limit by safety factor (1.0 down to 0.45)",
        ],
        "outputs": [
            "0–100 risk score and severity level",
            "Recommended safe speed (km/h) and hazard warnings",
        ],
    },
    "1-9": {
        "summary": "Fits linear wear trends to historical vehicle telemetry (brake pads, engine temperature, battery health, tire tread) to predict remaining kilometers before failure.",
        "inputs": [
            "Component type (brakes, engine temp, battery, tires)",
            "Historical (odometer_km, sensor_value) readings",
            "Warning and critical failure thresholds",
        ],
        "processing": [
            "Compute least-squares linear slope of sensor degradation vs odometer",
            "Check if latest reading has crossed warn or fail thresholds",
            "Project remaining km until trend line hits the failure threshold",
        ],
        "outputs": [
            "Component health status (OK / WARNING / CRITICAL)",
            "Estimated kilometers remaining before failure",
        ],
    },
    "1-10": {
        "summary": "Matches emergency incident types (medical, fire, crime, road accident) to required response units, dispatches the nearest available unit, and requests a green corridor.",
        "inputs": [
            "Unit pool (ambulance, fire, police) with (x, y) coordinates",
            "Incident type, location coordinates & severity (1–4)",
        ],
        "processing": [
            "Look up required unit types for the incident category",
            "Find nearest available unit per required role using Euclidean distance",
            "Compute ETA boosted by 1.3x priority speed for high-severity calls",
            "Mark unit busy and log green-corridor signal clearance request",
        ],
        "outputs": [
            "Assigned unit IDs, distances (km) and ETAs (min)",
            "Green-corridor clearance dispatch log",
        ],
    },

    # --- Category 2: Public Transportation ---
    "2-1": {
        "summary": "Runs a complete Perceive -> Predict -> Decide -> Act -> Learn bus operations loop: forecasts hourly demand, optimizes bus frequencies, chains timetables, prevents bus bunching, and handles demand surges.",
        "inputs": [
            "Historical hourly passenger demand & feedback corrections",
            "Fleet size (18 buses), bus capacity (60) & layover rules",
            "Real-time bus arrival delays & surge events",
        ],
        "processing": [
            "Optimize hourly trips/hour balancing passenger wait cost vs operating cost",
            "Chain departures greedily onto the minimum number of physical buses",
            "Hold ahead-of-schedule buses at stops to prevent bunching",
            "Inject idle buses when sudden crowd surges are detected",
        ],
        "outputs": [
            "Hourly frequency plan & vehicle chaining blocks",
            "Real-time headway holding actions & live interactive HTML prototype",
        ],
    },
    "2-2": {
        "summary": "Loads a trained Gradient-Boosted scikit-learn model (joblib) and historical route ridership data to forecast multi-step hourly passenger demand and recommend bus headways.",
        "inputs": [
            "Recent 14-day hourly passenger counts per route (CSV)",
            "Weather & calendar context (rain, temperature, holiday, event)",
            "Forecast horizon (hours) & optional route ID filter",
        ],
        "processing": [
            "Extract lag, rolling mean, and time-of-day features",
            "Run recursive multi-step prediction with trained demand_agent.joblib",
            "Convert predicted demand into required buses and suggested headway",
            "Tag each route-hour as LOW, NORMAL, HIGH, or CRITICAL crowding",
        ],
        "outputs": [
            "Hourly forecast & bus dispatch recommendation table",
            "Accuracy metrics JSON & Actual vs Predicted validation chart",
        ],
    },
    "2-3": {
        "summary": "Parses natural-language passenger commands to search transit routes, calculate adult/student/senior fares, enforce seat capacity limits, book tickets, and compute cancellation refunds.",
        "inputs": [
            "Natural-language user commands (search, book, bookings, cancel)",
            "Origin/destination, passenger name, seat count & fare tier",
        ],
        "processing": [
            "Match intent and extract route, passenger count & discount category",
            "Apply fare discounts (student 50% off, senior 40% off)",
            "Enforce max 6 seats per booking and live seat inventory",
            "Compute refund policy (100% if >24h before departure, else 50%)",
        ],
        "outputs": [
            "Matching schedules sorted by departure time",
            "Booking confirmation ID (e.g. BK00001) or refund summary",
        ],
    },
    "2-4": {
        "summary": "Coordinates four specialist sub-agents (BookingAgent, TripStatusAgent, PolicyFAQAgent, EscalationAgent) to answer passenger questions, check delays, and verify or cancel bookings safely.",
        "inputs": [
            "Natural-language passenger question or request",
            "Booking PNR + full name, trip ID, or policy topic",
        ],
        "processing": [
            "Route request to Booking, TripStatus, PolicyFAQ, or Escalation specialist",
            "Verify both PNR and passenger name before revealing or cancelling a booking",
            "Look up real-time trip delays, platforms, and policy FAQs",
        ],
        "outputs": [
            "Verified booking details, live trip delay/platform info, or policy answer",
            "Human escalation confirmation when issues require manual support",
        ],
    },
    "2-5": {
        "summary": "Karnataka Multi-Modal Transit Route Finder & 6-Step Corridor Optimizer covering Namma Metro (Purple, Green, Yellow), BMTC, KSRTC, NWKRTC, KKRTC, and Hubballi-Dharwad Chigari BRTS with data auditing, equity checks, and interactive trip planning.",
        "inputs": [
            "Origin & destination stops across 154 stations & 25 Karnataka routes",
            "Travel mode filter (all, metro, bus), step-free preference, or natural-language query",
            "Corridor timetable, AVL headway & ridership audit records",
        ],
        "processing": [
            "Resolve direct and 1-transfer multi-modal Metro + Bus + BRTS/KSRTC journeys",
            "Run 6-step diagnostic pipeline: inspect network, audit gaps/contradictions, analyze crowding",
            "Compare Options A/B/C and verify disability & senior hospital access equity",
        ],
        "outputs": [
            "Ranked multi-modal routes with ride/wait breakdown & step-free flags",
            "7-section verified optimization report, Matplotlib OTP/time charts & interactive UI",
        ],
    },
    "2-6": {
        "summary": "Full-stack multi-technology Crowd Management System combining a 6-zone Fruin Level-of-Service physics Digital Twin, a scikit-learn 15-minute surge forecaster, a verified-before-recommend intervention simulator, OpenCV HOG/heatmap crowd vision, SQLite audit memory, and an animated HTML5 Canvas control room.",
        "inputs": [
            "Live zone passenger counts & corridor capacities across 6 hub zones",
            "CCTV / uploaded photo / browser webcam frames for OpenCV detection",
            "Station scenario & operator gate/shuttle overrides",
        ],
        "processing": [
            "Compute Fruin Level-of-Service (A–F) density and corridor back-pressure",
            "Predict 15-minute-ahead zone density via HistGradientBoostingRegressor",
            "Simulate candidate gate/shuttle/reroute actions 8 minutes forward to verify peak reduction",
            "Detect pedestrians & render JET density heatmaps with OpenCV HOG + silhouettes",
        ],
        "outputs": [
            "Live animated HTML5 Canvas Digital Twin & Vision Control Room UI",
            "Verified AI interventions, Matplotlib mitigation curves & SQLite audit log",
        ],
    },
    "2-7": {
        "summary": "NammaRelay Transport Coordination Agent — LangGraph multi-agent system with NVIDIA NIM / OpenRouter gateway, Chroma RAG Bengaluru transit memory, OpenStreetMap Overpass station walkability audit, Google Routes / OpenRouteService baseline, restricted-Python Monte Carlo sandbox simulation, and Dispatcher HITL approval.",
        "inputs": [
            "Origin & destination stops across Bengaluru Rail, Namma Metro, and BMTC feeders",
            "Live disruption scenario (train delay, monsoon traffic, metro fault) & commuter/dispatcher role",
            "Optional API keys (NVIDIA NIM, OpenRouter, Google Maps, OpenRouteService, Tavily) with deterministic fallback",
        ],
        "processing": [
            "Input guardrails & PII redaction + Chroma vector RAG retrieval across Bengaluru interchange rules",
            "Parallel geospatial resolution, Google Routes / OpenRouteService / OSM walkability audit & disruption scoring",
            "Restricted-Python Monte Carlo transfer survival simulation & auto-pivot Plan B coordination",
        ],
        "outputs": [
            "Primary + Plan B synchronized Rail <-> Metro <-> Bus legs with transfer survival score",
            "Interactive NammaRelay Next.js Live Demo Studio, SSE trace stream & SQLite observability evals",
        ],
    },

    # --- Category 3: Railway Transportation ---
    "3-1": {
        "summary": "Manages station registrations and train schedules, detects track/time slot conflicts between trains, and resolves timetable overlaps by train priority.",
        "inputs": [
            "Station list & train IDs with origin, destination & departure time",
            "Travel duration (min) and priority level (1=high to 5=low)",
        ],
        "processing": [
            "Build schedule entries with arrival timestamps",
            "Scan for overlapping departure/arrival windows at shared stations",
            "Shift lower-priority trains to eliminate headway conflicts",
        ],
        "outputs": [
            "Conflict-free railway timetable",
            "Schedule adjustments and priority resolution report",
        ],
    },
    "3-2": {
        "summary": "Inspects railway track sections using vibration, temperature, and geometry deviation sensor streams to classify rail defects and flag maintenance priorities.",
        "inputs": [
            "Track section ID & length (km)",
            "Simulated sensor readings (vibration, temperature, geometry deviation mm)",
        ],
        "processing": [
            "Evaluate sensor readings against safety thresholds",
            "Identify defect types (Crack, Rail Wear, Misalignment, Broken Fastener)",
            "Assign severity (Low, Medium, High, Critical)",
        ],
        "outputs": [
            "Detected track defects list with locations and severity",
            "Section inspection summary and action alert",
        ],
    },
    "3-3": {
        "summary": "Monitors registered railway assets (locomotives, bogies, brakes, pantographs, wheelsets) and estimates failure risk and remaining useful life to auto-generate maintenance orders.",
        "inputs": [
            "Registered equipment IDs, types & install dates",
            "Operating hours, temperature, vibration & health scores",
        ],
        "processing": [
            "Track component degradation across operating cycles",
            "Compute failure probability and remaining days to threshold",
            "Generate prioritized preventive maintenance work orders",
        ],
        "outputs": [
            "Equipment health predictions and failure risk ratings",
            "Scheduled maintenance work orders",
        ],
    },
    "3-4": {
        "summary": "Continuously monitors live train positions, speeds, directions, and track IDs to detect unsafe separation distances and trigger collision warnings or emergency braking.",
        "inputs": [
            "Active train IDs, track IDs & travel directions (up/down)",
            "Real-time track position (km) and speed (km/h)",
            "Minimum safe separation threshold (2.0 km)",
        ],
        "processing": [
            "Compare pairwise train distances on shared tracks",
            "Check closing speeds and head-on or rear-end convergence",
            "Escalate from warning to automatic braking when gap < safe threshold",
        ],
        "outputs": [
            "Collision risk alerts and time-to-impact estimates",
            "Automated speed-reduction or emergency-stop commands",
        ],
    },
    "3-5": {
        "summary": "Monitors railway signalling hardware (GREEN, YELLOW, DOUBLE_YELLOW, RED, FAILED), detects signal faults, and issues safe movement authorities for approaching trains.",
        "inputs": [
            "Registered signal IDs, km locations & track IDs",
            "Live signal states and fault telemetry",
        ],
        "processing": [
            "Validate signal aspects against block occupancy rules",
            "Treat any FAILED signal as RED (stop/danger) immediately",
            "Compute permitted movement authority and speed restrictions",
        ],
        "outputs": [
            "Signal aspect status & movement authority grants",
            "Signal fault logs and safety fallback instructions",
        ],
    },
    "3-6": {
        "summary": "Tracks station passenger occupancy against capacity limits, predicts platform crowding density, assigns platforms, and issues crowd-control alerts.",
        "inputs": [
            "Station capacity and platform count",
            "Live passenger counts & arriving train schedules",
        ],
        "processing": [
            "Compute real-time occupancy density ratio (0.0 to 1.0)",
            "Assign arriving trains to least-congested available platforms",
            "Trigger gate-metering or crowd diversion alerts above threshold",
        ],
        "outputs": [
            "Station density levels and platform assignments",
            "Crowd-control recommendations and congestion alerts",
        ],
    },
    "3-7": {
        "summary": "Models train mass, power limits, and route gradients to optimize driving profiles (traction, coasting, regenerative braking) and reduce total traction energy.",
        "inputs": [
            "Train type (passenger/freight/highspeed), mass (tonnes) & max power",
            "Target speed profile, route distance & braking segments",
        ],
        "processing": [
            "Simulate energy draw across acceleration, cruise, and coasting phases",
            "Apply regenerative braking recovery factors on deceleration",
            "Compare baseline driving vs energy-optimized profile",
        ],
        "outputs": [
            "Recommended speed/coasting profile",
            "Total kWh consumed, energy regenerated & % savings",
        ],
    },

    # --- Category 4: Aviation ---
    "4-1": {
        "summary": "Optimizes airline flight schedules by assigning aircraft tails and crew pairings to flight legs, allocating airport slots, and performing real-time disruption recovery.",
        "inputs": [
            "Flight legs (origin, destination, departure/arrival windows)",
            "Available aircraft fleet & crew pairing constraints",
            "Simulated delay or aircraft unavailability disruptions",
        ],
        "processing": [
            "Assign compatible aircraft respecting turnaround & maintenance gaps",
            "Match qualified crew within duty-hour regulations",
            "Re-route or swap tails during disruptions to minimize passenger delay",
        ],
        "outputs": [
            "Optimized flight-to-aircraft & crew assignment schedule",
            "Disruption recovery plan & constraint verification test report",
        ],
    },
    "4-2": {
        "summary": "Coordinates sector air traffic using a deterministic radar simulator: detects losses of separation, evaluates runway crosswind/tailwind limits, and sequences arrivals with wake-turbulence spacing.",
        "inputs": [
            "Sector traffic snapshot JSON (aircraft positions, headings, speeds, altitudes, squawks)",
            "Runway headings, status & live weather (wind direction, speed, gusts, storm cells)",
            "Lookahead horizon (3–20 minutes)",
        ],
        "processing": [
            "Simulate future aircraft tracks to flag separation losses (<5 nm en-route / <3 nm terminal, <1000 ft)",
            "Calculate headwind, crosswind, and tailwind components per runway",
            "Sequence arrivals prioritizing emergencies (squawk 7700/7600) and wake spacing",
        ],
        "outputs": [
            "Radar sector map with 3-minute lookahead vectors & conflict rings",
            "Conflict alert table, runway wind suitability & ordered landing slots",
        ],
    },
    "4-3": {
        "summary": "Monitors per-flight-cycle sensor streams across 5 aircraft component types using gradient-boosted ML classifier & RUL regressor to score risk and raise prioritized maintenance work orders.",
        "inputs": [
            "Per-cycle sensor telemetry (engine, hydraulic pump, landing gear, brakes, APU)",
            "Trained failure_model.joblib (classifier + RUL regressor)",
            "Unit ID & cycle selection for lifecycle replay",
        ],
        "processing": [
            "Compute causal rolling means, standard deviations, slopes & baseline drift",
            "Predict P(failure within 30 cycles) and Remaining Useful Life (RUL)",
            "Apply risk policy (LOW / MEDIUM / HIGH / CRITICAL) and track state escalations",
        ],
        "outputs": [
            "Fleet health scan report & prioritized work orders",
            "Risk distribution chart & unit failure replay plot",
        ],
    },
    "4-5": {
        "summary": "Multi-agent aviation path planner using Dijkstra optimization over Indian & international airways, accounting for aircraft burn rates, headwinds/tailwinds, and closed airspace NOTAMs.",
        "inputs": [
            "Origin & destination airport codes (e.g. BLR, DEL, BOM, DXB, SIN)",
            "Optimization objective (fuel, time, distance, or cost)",
            "Aircraft type (A320, B737, A350) & airspace closure flags",
        ],
        "processing": [
            "Avoid closed airway segments (mock NOTAM restrictions)",
            "Compute wind-adjusted ground speed, flight hours & fuel burn per leg",
            "Run Dijkstra search for the chosen objective and check leg weather",
        ],
        "outputs": [
            "Optimal multi-leg flight route & leg-by-leg metrics",
            "Total distance (km), time (h), fuel (kg) & operating cost (USD)",
        ],
    },
    "4-7": {
        "summary": "Decision-support checkpoint screener that inspects bag manifests, officer incident reports, and baggage X-ray samples against prohibited-item rules, liquid/lithium limits, and behavior-only SOPs.",
        "inputs": [
            "Bag item manifest lines or custom checkpoint screening input",
            "Written officer incident report & baggage X-ray sample image",
            "Liquid volumes (ml) & lithium battery ratings (Wh / mAh)",
        ],
        "processing": [
            "Match items against PROHIBITED_ITEMS rulebook (weapons, explosives, sharps, flammables)",
            "Check 100 ml liquid & 100/160 Wh lithium battery limits (using 3.7V conversion for mAh)",
            "Score behavior-only indicators (no demographic profiling) & look up escalation SOP",
        ],
        "outputs": [
            "Color-coded threat level (CLEAR / LOW / MEDIUM / HIGH / CRITICAL)",
            "Itemized rule matches, officer action checklist & X-ray preview",
        ],
    },

    # --- Category 5: Shipping & Maritime ---
    "5-1": {
        "summary": "Executes a Perceive -> Reason -> Act maritime & land navigation loop: resolves global postal coordinates, queries OSRM road paths, estimates great-circle sea distances, and checks point weather.",
        "inputs": [
            "Origin & destination postal codes + ISO country codes (e.g. SG, NL, US, IN)",
            "Transport mode (land road routing or sea great-circle estimate)",
        ],
        "processing": [
            "Resolve postal coordinates (live Zippopotam.us or built-in offline cache)",
            "Compute great-circle nautical distance for sea voyages or OSRM path for land",
            "Estimate transit duration and surface any provider advisories",
        ],
        "outputs": [
            "Resolved port/city coordinates and distance estimate",
            "Route breakdown and transit time summary",
        ],
    },
    "5-2": {
        "summary": "Dependency-free 3D container stowage planner that packs cargo items inside a shipping container while checking weight limits, rotations, stackability, support ratio, and center of gravity.",
        "inputs": [
            "Container dimensions (L x W x H), max payload & floor load limits",
            "Cargo manifest (dimensions, weight, quantity, stackable & DG flags)",
        ],
        "processing": [
            "Generate candidate 3D origin placements and allowed item rotations",
            "Enforce top-load limits, >=80% base support & dangerous-goods separation",
            "Score placements for volume utilization, low CoG, and balance",
        ],
        "outputs": [
            "3D coordinates & rotation for every loaded unit",
            "Payload/volume utilization %, estimated CoG & unplaced cargo reasons",
        ],
    },
    "5-3": {
        "summary": "Schedules incoming vessels onto compatible port berths while allocating yard storage blocks, quay cranes/RTGs, and truck gate appointments against capacity limits.",
        "inputs": [
            "Berth specs (length, max draft, availability windows)",
            "Incoming vessel ETAs, dimensions, draft & cargo volumes",
            "Available port cranes, yard blocks & truck gate slots",
        ],
        "processing": [
            "Match each vessel to a feasible berth with non-overlapping time window",
            "Allocate cranes/RTGs and yard storage blocks for container discharge",
            "Schedule truck gate slots and compute berth/equipment utilization KPIs",
        ],
        "outputs": [
            "Berth allocation timetable & equipment assignment plan",
            "Port KPI summary (berth %, waiting time, exceptions)",
        ],
    },
    "5-4": {
        "summary": "Simulates ocean container voyages along multi-port routes using ISO-6346 container ID validation, great-circle position interpolation, reefer temperature alerts, and ETA tracking.",
        "inputs": [
            "ISO-6346 container IDs, cargo types & vessel routes",
            "Interactive commands (list, alerts, next <hours>, where is <ID>)",
        ],
        "processing": [
            "Validate container check digits per ISO-6346 standard",
            "Advance vessel positions along port legs based on speed & elapsed hours",
            "Monitor reefer temperature deviations and schedule delays",
        ],
        "outputs": [
            "Live container fleet table, coordinates & remaining nautical miles",
            "Delay/reefer warnings and suggested corrective actions",
        ],
    },
    "5-5": {
        "summary": "Executes the Maritime Safety Jupyter notebook logic across six sensor domains (collision CPA/TCPA, sea state, engine health, hull flooding, fire, and shallow/piracy zones).",
        "inputs": [
            "Wave height (m), wind speed (kn), visibility (nm)",
            "Engine temp (C), oil pressure (bar), hull leak & bilge water (cm)",
            "Water depth vs draft, piracy zone flag & nearby vessel CPA data",
        ],
        "processing": [
            "Compute Closest Point of Approach (CPA) & Time to CPA for nearby ships",
            "Score each of the 6 maritime hazard categories independently",
            "Aggregate total risk level into overall bridge safety status",
        ],
        "outputs": [
            "Per-category risk breakdown & overall safety status",
            "Actionable bridge officer recommendations",
        ],
    },
    "5-6": {
        "summary": "Uses dynamic programming over voyage legs and target ETA to adjust ship speeds dynamically for wave height and ocean currents, minimizing total bunker fuel burn.",
        "inputs": [
            "Voyage legs CSV (distance_nm, wave_m, wave_angle, current_kn)",
            "Target arrival ETA (hours)",
        ],
        "processing": [
            "Observe actual wave conditions on each completed leg",
            "Re-solve remaining speed schedule via dynamic programming over time",
            "Compare adaptive agent fuel burn against constant-speed baseline",
        ],
        "outputs": [
            "Leg-by-leg optimal vessel speeds (knots)",
            "Total hours, fuel consumed (tonnes) & % fuel saved vs baseline",
        ],
    },
    "5-7": {
        "summary": "Evaluates marine wind, gust, visibility, and wave forecasts at estimated arrival times for every waypoint along a voyage and recommends the safest departure delay (0–48h).",
        "inputs": [
            "Route waypoints JSON (name, lat, lon)",
            "Vessel speed (knots) & mode (synthetic storm demo or live Open-Meteo)",
        ],
        "processing": [
            "Calculate vessel ETA at each route waypoint",
            "Assess weather severity at each waypoint's arrival timestamp",
            "Simulate departure delays from 0 to 48 hours in 6-hour increments",
        ],
        "outputs": [
            "Waypoint-by-waypoint weather risk ratings",
            "Optimal departure delay recommendation to avoid severe storms",
        ],
    },

    # --- Category 6: Logistics and Supply Chain ---
    "6-1": {
        "summary": "Orders delivery stops nearest-first from a central depot, calculates cumulative ETAs against deadlines, flags late stops, and plots the routed map.",
        "inputs": [
            "Depot coordinates & vehicle speed (40 km/h)",
            "Delivery stops (ID, x, y coordinates, deadline hours)",
        ],
        "processing": [
            "Select nearest unvisited stop greedily at each step",
            "Accumulate travel time and flag stops exceeding deadline",
            "Render numbered route map highlighting late stops in red",
        ],
        "outputs": [
            "Ordered delivery schedule with ETAs & late flags",
            "Matplotlib route map PNG",
        ],
    },
    "6-2": {
        "summary": "Assigns high-velocity SKUs to warehouse slots closest to the loading dock and sorts warehouse pick lists in minimal walking-distance order.",
        "inputs": [
            "Warehouse slot IDs with distance to dock (m)",
            "Item pick frequencies (picks per day) & order item lists",
        ],
        "processing": [
            "Sort items by pick frequency descending and slots by dock distance ascending",
            "Pair fastest-moving items with nearest dock slots",
            "Sort pick list items by assigned slot distance",
        ],
        "outputs": [
            "Slot-to-item assignment mapping & ordered pick list",
            "Matplotlib bar chart of picks/day by dock distance",
        ],
    },
    "6-3": {
        "summary": "Partitions last-mile parcel stops across multiple couriers using an angular sweep around the hub, then sequences each courier's stops nearest-first.",
        "inputs": [
            "Hub coordinates, courier count & max capacity per courier",
            "Parcel stop list (ID, x, y)",
        ],
        "processing": [
            "Sort all parcels by polar angle around the hub (sweep clustering)",
            "Split balanced chunks across couriers within capacity",
            "Order each courier's route nearest-first from the hub",
        ],
        "outputs": [
            "Per-courier stop sequences",
            "Matplotlib multi-courier route map PNG",
        ],
    },
    "6-4": {
        "summary": "Computes average daily consumption, reorder point (lead time + safety stock), and exact replenishment order quantity from sales history and on-hand stock.",
        "inputs": [
            "Daily sales array & current on-hand stock",
            "Supplier lead time (days), safety buffer & target cover days",
        ],
        "processing": [
            "Calculate mean daily demand & reorder threshold",
            "Determine if on-hand stock has fallen at or below reorder point",
            "Compute replenishment order quantity to restore full cover",
        ],
        "outputs": [
            "Avg daily usage, reorder point & recommended order quantity",
            "Matplotlib stock depletion curve vs reorder line PNG",
        ],
    },
    "6-5": {
        "summary": "Forecasts upcoming daily shipment demand using same-weekday historical averaging (falling back to overall mean when a weekday lacks history).",
        "inputs": [
            "Historical daily shipment counts & starting weekday index",
            "Number of future days to forecast",
        ],
        "processing": [
            "Group historical observations by day of week (Mon–Sun)",
            "Average matching weekday observations for each future day",
            "Plot historical curve seamlessly joined to forecasted trajectory",
        ],
        "outputs": [
            "Daily shipment forecast array",
            "Matplotlib demand timeline chart PNG",
        ],
    },
    "6-6": {
        "summary": "Compares freight carriers on rate per kg-km, transit speed, and weight capacity to book the lowest-cost feasible carrier that meets the shipment deadline.",
        "inputs": [
            "Carrier tariffs (rate_per_kg_km, days_per_1000km, max_kg)",
            "Shipment weight (kg), distance (km) & max allowed days",
        ],
        "processing": [
            "Compute transit days and total freight cost per carrier",
            "Filter out carriers exceeding max_kg or deadline",
            "Pick the minimum-cost feasible carrier and record shipment state",
        ],
        "outputs": [
            "Selected carrier, freight cost, transit days & booking state",
            "Matplotlib carrier cost comparison bar chart PNG",
        ],
    },
    "6-7": {
        "summary": "Evaluates every supplier and transporter combination for item availability, unit + transport cost, and combined lead + transit days to select the cheapest on-time sourcing plan.",
        "inputs": [
            "Supplier catalog (item, unit price, lead_days)",
            "Transporter catalog (cost_per_unit, transit_days)",
            "Required item, quantity & need-by deadline (days)",
        ],
        "processing": [
            "Enumerate valid supplier + transporter pairs matching the item",
            "Filter pairs whose (lead_days + transit_days) <= need_by_days",
            "Select pair minimizing total landed cost",
        ],
        "outputs": [
            "Optimal supplier + transporter pair, total cost & delivery days",
            "Matplotlib sourcing cost comparison chart PNG",
        ],
    },
    "6-8": {
        "summary": "Logs timestamped parcel milestone events, reports current location and status, flags stalled parcels exceeding idle thresholds, and renders a step-timeline chart.",
        "inputs": [
            "Parcel ID & milestone events (time_h, status, location)",
            "Current check time & max idle threshold (24h)",
        ],
        "processing": [
            "Sort logged tracking events chronologically",
            "Determine latest status and time elapsed since last scan",
            "Flag parcel as delayed if non-delivered and idle > threshold",
        ],
        "outputs": [
            "Latest parcel status, location & delay flag",
            "Matplotlib step-function tracking timeline PNG",
        ],
    },
    "6-9": {
        "summary": "Calculates route fuel expenses factoring in distance, traffic congestion multipliers, vehicle fuel efficiency, and fuel price to choose the cheapest route.",
        "inputs": [
            "Candidate routes (distance km & traffic fuel multiplier)",
            "Vehicle efficiency (km/L) & fuel price per litre",
        ],
        "processing": [
            "Compute effective fuel burned = km * traffic / km_per_litre",
            "Multiply by fuel price to get cost per candidate route",
            "Select lowest-cost route and highlight in chart",
        ],
        "outputs": [
            "Best route name, fuel cost & full cost comparison",
            "Matplotlib fuel cost by route chart PNG",
        ],
    },
    "6-10": {
        "summary": "Allocates outbound shipment loads to fleet vehicles by processing largest loads first and assigning each to the smallest free vehicle with enough capacity.",
        "inputs": [
            "Fleet vehicles with payload capacities (kg)",
            "Outbound demand loads (order ID -> kg)",
        ],
        "processing": [
            "Sort demands largest-first (best-fit decreasing heuristic)",
            "Find the smallest remaining free vehicle >= load kg",
            "Track any unallocated loads if fleet capacity is exhausted",
        ],
        "outputs": [
            "Vehicle-to-order allocation map & unallocated list",
            "Matplotlib capacity vs allocated load bar chart PNG",
        ],
    },

    # --- Category 7: Advanced Agentic AI Systems ---
    "7-1": {
        "summary": "Fuses noisy loop-detector and speed-camera road telemetry with an Exponential Moving Average (EMA), classifies road congestion, computes Webster-style adaptive signal splits, and grants ambulance green corridors.",
        "inputs": [
            "Noisy per-minute loop-detector / speed-camera volume & speed readings",
            "Green-corridor pre-emption requests from Emergency Management",
        ],
        "processing": [
            "Smooth road readings with Exponential Moving Average (EMA)",
            "Classify roads (FREE / MODERATE / HEAVY / JAMMED) & compute 0–100 Congestion Index",
            "Split intersection green times Webster-style and pre-empt signals for ambulances",
        ],
        "outputs": [
            "City congestion index, top hotspots & adaptive NS/EW signal green timings",
            "Published traffic.update events on the multi-agent Message Bus",
        ],
    },
    "7-2": {
        "summary": "Computes optimal city paths via A* search using live BPR travel-time congestion, weather slowdowns, road-closure avoidance from Safety Monitoring, and priority green-corridor routing for ambulances.",
        "inputs": [
            "6x6 city junction graph (120 directed roads) & live BPR congestion + weather factors",
            "Origin, destination, emergency flag & road.blocked / road.reopened events",
        ],
        "processing": [
            "Compute edge travel time via BPR delay model (free-flow x congestion x weather)",
            "Run admissible-heuristic A* shortest-time search avoiding accident closures",
            "Apply emergency speed advantage when green corridor is active",
        ],
        "outputs": [
            "Optimal junction path, ETA (minutes) & distance (km)",
            "route.plan service responses for Fleet & Emergency agents",
        ],
    },
    "7-3": {
        "summary": "Coordinates a 16-car mixed electric/petrol fleet by matching waiting passengers via greedy pickup ETA + wait bonus, verifying EV battery feasibility, resolving vehicle claims, and rebalancing idle cars to surge zones.",
        "inputs": [
            "Waiting passenger ride requests & idle/active vehicle positions",
            "Route ETAs, EV battery feasibility checks & demand.forecast zones",
        ],
        "processing": [
            "Score (passenger, vehicle) pairs by pickup ETA minus wait-time priority bonus",
            "Query Energy (energy.can_serve) and Decision-Making (decision.claim) before dispatch",
            "Re-route trips around road closures and rebalance idle cars toward predicted demand",
        ],
        "outputs": [
            "Passenger trip assignments, pickup/completion logs & rebalancing moves",
            "fleet.assigned, trip.completed & fleet.rebalanced bus events",
        ],
    },
    "7-4": {
        "summary": "Monitors city road speeds for sudden collapse (<25% of learned EMA baseline for 2 minutes) confirmed via simulated CCTV, closes accident roads, computes road risk scores, and issues rain/fog speed advisories.",
        "inputs": [
            "Per-road speed streams & historical EMA speed baselines",
            "Weather state (CLEAR / RAIN / FOG) & road accident logs",
        ],
        "processing": [
            "Run Automatic Incident Detection (AID) + simulated CCTV confirmation",
            "Score per-road safety risk (0–1) from speed anomalies, congestion & weather",
            "Publish road closures and trigger emergency alerts on confirmed crashes",
        ],
        "outputs": [
            "Confirmed accident alerts, road.blocked events & weather speed advisories",
            "Per-road risk ratings across the city grid",
        ],
    },
    "7-5": {
        "summary": "Runs Holt's linear exponential smoothing (level + trend) per city zone every 5 minutes to forecast ride demand, benchmark MAE against a naive baseline, and flag demand surges (>1.6x long-run average).",
        "inputs": [
            "Observed 5-minute ride request counts per zone and city-wide",
            "Holt smoothing parameters (alpha level, beta trend)",
        ],
        "processing": [
            "Update level and trend equations for each zone's time-series model",
            "Forecast next-window ride demand and compare MAE vs naive baseline",
            "Detect surge zones exceeding 1.6x long-run average demand",
        ],
        "outputs": [
            "Zone-by-zone demand forecasts, surge flags & MAE accuracy metrics",
            "demand.forecast bus events guiding Fleet rebalancing & City Policy",
        ],
    },
    "7-6": {
        "summary": "Manages full emergency incident lifecycles from detection to road reopening: queues incidents by severity, dispatches the nearest ambulance via emergency A* routing, requests a traffic green corridor, and clears the road.",
        "inputs": [
            "safety.incident_detected alerts with road, severity & coordinates",
            "2 ambulance units & emergency-mode Route Planning + Traffic pre-emption",
        ],
        "processing": [
            "Prioritize incident queue by severity (major accidents first)",
            "Dispatch lowest-ETA ambulance and request green corridor along route",
            "Track arrival, on-scene clearance, and reopen road once cleared",
        ],
        "outputs": [
            "Dispatch ETAs, response-time metrics & green-corridor requests",
            "emergency.dispatched, emergency.on_scene & road.reopened events",
        ],
    },
    "7-7": {
        "summary": "Monitors EV fleet battery state-of-charge, selects the optimal 50 kW charging station (drive time + queue wait), performs opportunistic off-peak smart charging, verifies trip range feasibility, and accounts for CO2 avoided.",
        "inputs": [
            "EV battery levels (%), vehicle locations & 3 charging stations (2 ports each)",
            "Time-of-day electricity tariffs & trip distance feasibility requests",
        ],
        "processing": [
            "Send EVs below 25% SOC (or <45% off-peak) to lowest total-wait station",
            "Verify EV trip range + safe reserve before Fleet assigns passenger trips",
            "Track kWh charged, electricity cost, fuel saved & net CO2 avoided",
        ],
        "outputs": [
            "Charging schedules, energy.can_serve verdicts & CO2 savings ledger",
            "energy.charge_scheduled & energy.update bus events",
        ],
    },
    "7-8": {
        "summary": "Acts as the multi-agent coordinator: arbitrates competing vehicle claims by priority (energy-critical p3 > passenger trip p2 > rebalancing p1 without interrupting passengers), tunes global city policy with hysteresis, and tracks KPIs.",
        "inputs": [
            "Competing vehicle resource claims from Fleet & Energy agents",
            "City-wide traffic, demand, energy & safety updates on the Message Bus",
        ],
        "processing": [
            "Resolve vehicle conflicts by priority while protecting active passenger trips",
            "Update global city policies (congestion avoidance, rebalancing) with hysteresis",
            "Aggregate system KPIs (trips completed, wait times, response times, CO2)",
        ],
        "outputs": [
            "Logged conflict arbitration decisions & policy.update broadcasts",
            "System-wide multi-agent KPI summary",
        ],
    },

    # --- Category 8: Potential Student Project Ideas (CSE-AIML) ---
    "8-1": {
        "summary": "Allocates adaptive green signal durations across four intersection approaches proportional to simulated YOLO per-lane vehicle counts while guaranteeing minimum green floors.",
        "inputs": ["Four-way lane names", "Simulated YOLO vehicle counts per lane", "Cycle duration (120s) & min green (10s)"],
        "processing": ["Reserve minimum green time per lane", "Distribute remaining cycle budget proportional to lane vehicle count"],
        "outputs": ["Per-cycle lane vehicle counts & allocated green seconds"],
    },
    "8-2": {
        "summary": "Scans simulated vehicle track frames for pairs of stopped vehicles (< 2 m/s) within close proximity (< 10 m) to flag potential road collisions.",
        "inputs": ["Simulated vehicle positions (x) and speeds per frame", "Stop speed & proximity thresholds"],
        "processing": ["Filter vehicles with speed below stop threshold", "Check pairwise spatial proximity across stopped vehicles"],
        "outputs": ["Frame-by-frame collision alert pairs or clear status"],
    },
    "8-3": {
        "summary": "Computes the Eye Aspect Ratio (EAR) from 6 facial eye landmarks across consecutive video frames and fires a drowsiness alert when eyes stay closed for 15 consecutive frames.",
        "inputs": ["6 simulated eye landmark coordinates per frame", "EAR threshold (0.21) & consecutive frame limit (15)"],
        "processing": ["Calculate vertical-to-horizontal Eye Aspect Ratio", "Increment consecutive closed-frame counter or reset on open eye"],
        "outputs": ["Real-time DROWSINESS ALERT logs with EAR values"],
    },
    "8-4": {
        "summary": "Trains a tabular Q-learning agent over 300 episodes to choose the best bus dispatch headway (5, 10, 15, or 20 min) for every hour of the day against peak/off-peak demand.",
        "inputs": ["24-hour simulated demand curve (morning/evening peaks)", "Candidate headways [5, 10, 15, 20] min"],
        "processing": ["Run Q-learning updates balancing unmet passenger penalty vs bus operating cost", "Select optimal learned headway per hour"],
        "outputs": ["Learned 24-hour bus headway schedule"],
    },
    "8-5": {
        "summary": "Reads simulated IoT engine temperature, vibration, and oil pressure telemetry over 100 operating days to compute a 0–100 vehicle health score and schedule maintenance.",
        "inputs": ["Simulated IoT sensor drift (engine temp, vibration, oil pressure)", "Safety warning limits"],
        "processing": ["Calculate threshold exceedance penalties across all 3 sensors", "Convert penalties into a composite 0–100 health score"],
        "outputs": ["Day-by-day vehicle health score & maintenance flag"],
    },
    "8-6": {
        "summary": "Evaluates vehicle-to-delivery-request permutations over 2D city coordinates to find the minimum-total-distance fleet assignment.",
        "inputs": ["Vehicle depot coordinates & delivery request coordinates"],
        "processing": ["Compute Euclidean distances across vehicle-request pairs", "Search permutations to minimize total fleet travel distance"],
        "outputs": ["Optimal vehicle-to-request mapping & total distance (km)"],
    },
    "8-7": {
        "summary": "Plans a collision-free delivery path on a 12x8 grid map with random obstacles using Breadth-First Search (BFS) and re-plans when new obstacles appear.",
        "inputs": ["12x8 grid dimensions, start (0,0), goal & obstacle coordinates"],
        "processing": ["Run BFS shortest-path search avoiding obstacles", "Detect newly blocked cells and re-run BFS"],
        "outputs": ["Grid path coordinates & step count"],
    },
    "8-8": {
        "summary": "Simulates IoT parking slot occupancy updates across 20 slots and guides incoming drivers to the nearest vacant slot relative to the entrance.",
        "inputs": ["20 parking slot occupancy states & entrance index"],
        "processing": ["Simulate stochastic IoT slot arrivals/departures", "Select minimum-distance free slot from entrance"],
        "outputs": ["Per-round free slot count & nearest slot guidance"],
    },
    "8-9": {
        "summary": "Inspects simulated track sensor signals across rail segments using statistical z-score anomaly detection to pinpoint crack or gap defects.",
        "inputs": ["200-sample track sensor signal per segment", "Z-score anomaly threshold (3.0)"],
        "processing": ["Compute segment mean & standard deviation", "Flag sample indices whose z-score exceeds threshold"],
        "outputs": ["Segment status (clear or DEFECT at sample range)"],
    },
    "8-10": {
        "summary": "Coordinates Traffic, Parking, and Bus sub-agents across city simulation steps to emit combined congestion, park-and-ride diversion, and extra-bus dispatch decisions.",
        "inputs": ["Per-step reports from Traffic, Parking & Bus agents"],
        "processing": ["Check traffic congestion > 0.8, parking free_ratio < 0.05 & waiting_pax > 150", "Combine triggered actions into city-wide coordinator directives"],
        "outputs": ["Step-by-step coordinated smart-city action plan"],
    },
}
