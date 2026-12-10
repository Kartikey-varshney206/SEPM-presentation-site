"""
Bus Scheduling Agent - one-file demo (pure Python 3.8+, no dependencies)

Agent loop:  PERCEIVE -> PREDICT -> DECIDE -> ACT -> LEARN
Layers:
  1. Demand forecaster      (hourly demand + learned correction from feedback)
  2. Frequency optimizer    (buses/hour per hour, min wait + cost, fleet limit)
  3. Timetable + vehicle scheduler (greedy chaining with layover, min fleet)
  4. Real-time controller   (headway-based holding to stop bus bunching)
  5. Event handler          (surge -> add extra trips using idle buses)

Run:  python bus_scheduling_agent.py
"""
import heapq
import math
import random

random.seed(42)

# ----------------------------- CONFIG ---------------------------------------
CFG = dict(
    bus_capacity=60,
    max_load_factor=0.85,
    round_trip_min=80,        # time a bus needs to come back to the terminal
    layover_min=5,
    fleet_size=18,
    min_trips_per_hour=2,     # equity: never cut below this
    max_trips_per_hour=20,
    value_of_time=2.0,        # cost per passenger-minute waiting
    cost_per_trip=400.0,      # operating cost per bus trip
    first_hour=5,
    last_hour=23,
)

# Base (historical) passengers per hour entering the route at the terminal side
BASE_DEMAND = {5: 80, 6: 200, 7: 520, 8: 700, 9: 480, 10: 300, 11: 260, 12: 280,
               13: 270, 14: 260, 15: 330, 16: 480, 17: 690, 18: 740, 19: 520,
               20: 330, 21: 220, 22: 140, 23: 80}


# ----------------------------- 1. PREDICT -----------------------------------
class DemandForecaster:
    """Historical profile x learned multiplicative correction (the LEARN step)."""

    def __init__(self, base):
        self.base = dict(base)
        self.correction = {h: 1.0 for h in base}

    def predict(self, hour, event_boost=0):
        return self.base[hour] * self.correction[hour] + event_boost

    def learn(self, hour, observed, lr=0.3):
        predicted = self.base[hour] * self.correction[hour]
        ratio = observed / max(predicted, 1)
        self.correction[hour] *= (1 - lr) + lr * ratio   # exponential smoothing


# ----------------------------- 2. DECIDE: frequency -------------------------
def optimise_frequency(demand_by_hour, cfg=CFG):
    """
    For each hour pick trips/hour n that minimises
        wait_cost + operating_cost
    subject to:
        capacity:     n * cap * max_load >= demand
        fleet:        ceil(n * round_trip / 60) <= fleet_size
        equity floor: n >= min_trips_per_hour
    Expected wait for random arrivals with even headway = 30/n minutes.
    """
    plan = {}
    for h, d in demand_by_hour.items():
        best_n, best_cost = None, float("inf")
        for n in range(cfg["min_trips_per_hour"], cfg["max_trips_per_hour"] + 1):
            if n * cfg["bus_capacity"] * cfg["max_load_factor"] < d:
                continue
            if math.ceil(n * (cfg["round_trip_min"] + cfg["layover_min"]) / 60) > cfg["fleet_size"]:
                continue
            cost = (d * (30.0 / n) * cfg["value_of_time"]) + n * cfg["cost_per_trip"]
            if cost < best_cost:
                best_n, best_cost = n, cost
        if best_n is None:  # demand exceeds what fleet can carry -> use max feasible
            best_n = min(cfg["max_trips_per_hour"],
                         int(cfg["fleet_size"] * 60 / (cfg["round_trip_min"] + cfg["layover_min"])))
        plan[h] = best_n
    return plan


def build_timetable(plan):
    """Evenly spaced departures within each hour -> list of minutes since 00:00."""
    deps = []
    for h, n in sorted(plan.items()):
        deps += [round(h * 60 + i * 60.0 / n, 1) for i in range(n)]
    return deps


# ----------------------------- 3. DECIDE: vehicle scheduling ----------------
def schedule_vehicles(departures, cfg=CFG):
    """Greedy chaining: reuse the bus that becomes free earliest; else add a bus."""
    free = []                      # heap of (time_free, bus_id)
    assignment, n_buses = [], 0
    for t in sorted(departures):
        if free and free[0][0] <= t:
            _, bus = heapq.heappop(free)
        else:
            n_buses += 1
            bus = n_buses
        assignment.append((t, bus))
        heapq.heappush(free, (t + cfg["round_trip_min"] + cfg["layover_min"], bus))
    return assignment, n_buses


# ----------------------------- 4. ACT: real-time control --------------------
def simulate_corridor(departures, n_stops=10, pax_rate_per_stop=1.6,
                      control=False, target_headway=None, seed=1):
    """
    One-direction corridor simulation.
      - passengers arrive per minute per stop (pax_rate_per_stop)
      - dwell time grows with boarders -> the classic bunching feedback loop
      - control=True: holding strategy keeps headway >= 0.8 * target
    Returns metrics dict.
    """
    rnd = random.Random(seed)
    departures = sorted(departures)
    if target_headway is None:
        gaps = [b - a for a, b in zip(departures, departures[1:])]
        target_headway = sum(gaps) / len(gaps)

    last_dep = [None] * n_stops          # last departure time at each stop
    dep_at_stop = [[] for _ in range(n_stops)]
    wait_total, boarded_total = 0.0, 0
    holds = 0.0

    for t0 in departures:
        t = t0
        for s in range(n_stops):
            if s > 0:  # travel between stops, noisy
                t += rnd.lognormvariate(math.log(2.0), 0.35)
            # no overtaking: must wait for bus ahead to clear the stop
            if last_dep[s] is not None:
                t = max(t, last_dep[s] + 0.3)
            gap = (t - last_dep[s]) if last_dep[s] is not None else target_headway
            boarders = max(0, int(rnd.gauss(pax_rate_per_stop * gap,
                                            math.sqrt(pax_rate_per_stop * gap))))
            boarders = min(boarders, 60)
            dwell = 0.3 + 0.03 * boarders       # minutes
            depart = t + dwell
            if control and last_dep[s] is not None and s > 0:
                min_dep = last_dep[s] + 0.8 * target_headway
                hold = min(max(0.0, min_dep - depart), 3.0)  # cap hold at 3 min
                depart += hold
                holds += hold
            wait_total += boarders * gap / 2.0
            boarded_total += boarders
            last_dep[s] = depart
            dep_at_stop[s].append(depart)
            t = depart

    # headway regularity at the last stop (coefficient of variation)
    d = dep_at_stop[-1]
    hws = [b - a for a, b in zip(d, d[1:])]
    mean = sum(hws) / len(hws)
    std = math.sqrt(sum((x - mean) ** 2 for x in hws) / len(hws))
    bunched = sum(1 for x in hws if x < 0.25 * mean) / len(hws)
    return dict(avg_wait=wait_total / max(boarded_total, 1), headway_cv=std / mean,
                bunching_rate=bunched, total_hold_min=holds,
                trip_time=d[-1] - departures[-1])


# ----------------------------- 5. EVENT HANDLING ----------------------------
def handle_event(plan, forecaster, event_hour, extra_pax, cfg=CFG):
    """Surge near stadium: re-optimise that hour with boosted demand."""
    boosted = {event_hour: forecaster.predict(event_hour, event_boost=extra_pax)}
    new_plan = dict(plan)
    new_plan[event_hour] = optimise_frequency(boosted, cfg)[event_hour]
    return new_plan


# ----------------------------- AGENT ----------------------------------------
class BusSchedulingAgent:
    def __init__(self):
        self.forecaster = DemandForecaster(BASE_DEMAND)
        self.plan, self.timetable, self.assignment, self.fleet_needed = {}, [], [], 0

    def plan_day(self):
        demand = {h: self.forecaster.predict(h) for h in range(CFG["first_hour"],
                                                                CFG["last_hour"] + 1)}
        self.plan = optimise_frequency(demand)
        self._rebuild()

    def _rebuild(self):
        self.timetable = build_timetable(self.plan)
        self.assignment, self.fleet_needed = schedule_vehicles(self.timetable)

    def react_to_event(self, hour, extra_pax):
        before = self.plan[hour]
        self.plan = handle_event(self.plan, self.forecaster, hour, extra_pax)
        self._rebuild()
        return before, self.plan[hour]

    def learn_from_day(self, observed):
        for h, obs in observed.items():
            self.forecaster.learn(h, obs)


# ----------------------------- DEMO -----------------------------------------
def main():
    agent = BusSchedulingAgent()

    print("=" * 66)
    print("STEP 1  Day-ahead plan (forecast -> optimise -> timetable -> vehicles)")
    print("=" * 66)
    agent.plan_day()
    print(f"{'Hour':>5} {'Demand':>8} {'Trips/h':>8} {'Headway(min)':>13}")
    for h, n in agent.plan.items():
        print(f"{h:>5} {agent.forecaster.predict(h):>8.0f} {n:>8} {60 / n:>13.1f}")
    print(f"\nTotal trips: {len(agent.timetable)} | Buses needed: "
          f"{agent.fleet_needed} (fleet available: {CFG['fleet_size']})")
    print("First 5 assignments (departure min -> bus):",
          [(f"{int(t // 60):02d}:{int(t % 60):02d}", f"Bus{b}")
           for t, b in agent.assignment[:5]])

    print("\n" + "=" * 66)
    print("STEP 2  Real-time control: peak hour (08:00-10:00) corridor simulation")
    print("=" * 66)
    peak = [t for t in agent.timetable if 8 * 60 <= t < 10 * 60]
    # average over several random days for a fair comparison
    def avg(control):
        runs = [simulate_corridor(peak, control=control, seed=s) for s in range(30)]
        return {k: sum(r[k] for r in runs) / len(runs) for k in runs[0]}
    base, ctrl = avg(False), avg(True)
    print(f"{'Metric':<22}{'No control':>12}{'Agent holding':>15}")
    for k, label in [("avg_wait", "Avg wait (min)"), ("headway_cv", "Headway CV"),
                     ("bunching_rate", "Bunching rate"),
                     ("trip_time", "Last-bus trip (min)")]:
        print(f"{label:<22}{base[k]:>12.2f}{ctrl[k]:>15.2f}")

    print("\n" + "=" * 66)
    print("STEP 3  Event: cricket match ends 22:00, +400 passengers")
    print("=" * 66)
    before, after = agent.react_to_event(hour=22, extra_pax=400)
    print(f"22:00 hour trips: {before} -> {after} "
          f"(headway {60 / before:.1f} -> {60 / after:.1f} min)")
    print(f"Buses needed now: {agent.fleet_needed} / {CFG['fleet_size']}")

    print("\n" + "=" * 66)
    print("STEP 4  Learning: observed demand was 15% higher in the morning peak")
    print("=" * 66)
    observed = {h: BASE_DEMAND[h] * 1.15 for h in (7, 8, 9)}
    for day in range(1, 4):
        agent.learn_from_day(observed)
        print(f"After day {day}: 08:00 forecast = {agent.forecaster.predict(8):.0f} "
              f"(observed {observed[8]:.0f})")
    agent.plan_day()
    print(f"Re-planned 08:00 trips/hour: {agent.plan[8]}")


if __name__ == "__main__":
    main()
