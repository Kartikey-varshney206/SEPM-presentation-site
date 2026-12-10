"""
Container Tracking Agent - AI Agents in Shipping and Maritime
Agent cycle: PERCEIVE (position events) -> REASON (ETA, risk) -> ACT (alerts, answers)
Data is simulated. Needs Python 3.8+ only.

Run:   python container_tracking_agent.py
Demo:  python container_tracking_agent.py --demo
"""
import math
import random
import re
import string
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta

PORTS = {  # name: (latitude, longitude)
    "Shanghai": (31.23, 121.49), "Singapore": (1.26, 103.84),
    "Colombo": (6.95, 79.84), "Mumbai": (18.95, 72.95),
    "Chennai": (13.10, 80.30), "Dubai": (25.01, 55.06),
    "Suez": (29.97, 32.55), "Rotterdam": (51.95, 4.14),
}


# ---------- Helpers ----------
def check_digit(prefix):
    """ISO 6346 check digit for 4 letters + 6 digits."""
    values, n = {}, 10
    for letter in string.ascii_uppercase:
        if n % 11 == 0:          # multiples of 11 are skipped
            n += 1
        values[letter] = n
        n += 1
    total = sum((values[c] if c.isalpha() else int(c)) * 2 ** i
                for i, c in enumerate(prefix))
    return total % 11 % 10


def is_valid_id(cid):
    return bool(re.fullmatch(r"[A-Z]{3}[UJZ]\d{7}", cid)) and check_digit(cid[:10]) == int(cid[10])


def make_id(prefix):
    return prefix + str(check_digit(prefix))


def distance_nm(a, b):
    """Great-circle distance in nautical miles (ignores land and canals)."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 2 * 3440.065 * math.asin(math.sqrt(h))


# ---------- Data model ----------
@dataclass
class Container:
    cid: str
    cargo: str
    vessel: str
    route: list                  # port names, origin first
    speed: float                 # knots
    deadline_days: float         # promised delivery, days from start
    reefer_target: float = None  # degrees C, refrigerated cargo only
    leg: int = 0
    done_on_leg: float = 0.0
    temperature: float = None
    status: str = "IN TRANSIT"
    history: list = field(default_factory=list)
    active_alerts: set = field(default_factory=set)

    def leg_length(self, i):
        return distance_nm(PORTS[self.route[i]], PORTS[self.route[i + 1]])

    def remaining_nm(self):
        if self.status == "DELIVERED":
            return 0.0
        rest = sum(self.leg_length(i) for i in range(self.leg, len(self.route) - 1))
        return rest - self.done_on_leg

    def position(self):
        if self.status == "DELIVERED":
            return PORTS[self.route[-1]]
        a, b = PORTS[self.route[self.leg]], PORTS[self.route[self.leg + 1]]
        f = self.done_on_leg / self.leg_length(self.leg)
        return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)


# ---------- Agent ----------
class TrackingAgent:
    def __init__(self, seed=42):
        self.seed = seed
        self.rng = random.Random(seed)
        self.start = self.now = datetime.now().replace(second=0, microsecond=0)
        self.containers = {}
        self.alerts = []

    def add(self, c):
        if not is_valid_id(c.cid):
            raise ValueError(f"Invalid container number: {c.cid}")
        if len(c.route) < 2 or any(p not in PORTS for p in c.route):
            raise ValueError(f"Route needs 2+ known ports: {', '.join(PORTS)}")
        if c.speed <= 0:
            raise ValueError("Speed must be positive")
        c.temperature = c.reefer_target
        c.history.append((self.now, f"Departed {c.route[0]} on {c.vessel}"))
        self.containers[c.cid] = c

    # PERCEIVE: simulate what GPS / IoT sensors would report
    def perceive(self, c):
        # conditions stay the same for a 6-hour block
        block = int((self.now - self.start).total_seconds() // 21600)
        self.rng.seed(f"{self.seed}-{c.cid}-{block}")
        delayed = self.rng.random() < 0.08
        c.status = "DELAYED" if delayed else "IN TRANSIT"
        c.done_on_leg += c.speed * (0.4 if delayed else self.rng.uniform(0.92, 1.05))
        while c.done_on_leg >= c.leg_length(c.leg):
            c.done_on_leg -= c.leg_length(c.leg)
            c.leg += 1
            c.history.append((self.now, f"Arrived {c.route[c.leg]}"))
            if c.leg == len(c.route) - 1:
                c.status, c.done_on_leg = "DELIVERED", 0.0
                break
        if c.reefer_target is not None:
            fault = self.rng.random() < 0.05
            c.temperature = round(c.reefer_target + (self.rng.uniform(4, 8) if fault
                                  else self.rng.uniform(-1, 1)), 1)

    # REASON: predict arrival and detect problems
    def eta(self, c):
        return self.now + timedelta(hours=c.remaining_nm() / c.speed)

    def assess(self, c):
        issues = {}
        if c.status == "DELIVERED":
            return issues
        deadline = self.start + timedelta(days=c.deadline_days)
        late = (self.eta(c) - deadline).total_seconds() / 86400
        if late > 0:
            issues["LATE"] = (f"ETA is {late:.1f} days past deadline",
                              "inform customer and check faster transshipment")
        if c.status == "DELAYED":
            issues["SLOW"] = ("vessel has slowed (weather or congestion)",
                              "monitor and recalculate ETA")
        if c.reefer_target is not None and c.temperature - c.reefer_target > 3:
            issues["TEMP"] = (f"temperature {c.temperature}C, target {c.reefer_target}C",
                              "ask crew to inspect the reefer unit now")
        return issues

    # ACT: raise each alert once, until the problem clears
    def act(self, c):
        issues = self.assess(c)
        new = [f"[{self.now:%d-%b %H:%M}] {kind} {c.cid}: {problem} -> {action}"
               for kind, (problem, action) in issues.items()
               if kind not in c.active_alerts]
        c.active_alerts = set(issues)
        self.alerts.extend(new)
        return new

    def step(self, hours=12):
        """Advance simulated time, one hour at a time."""
        new = []
        for _ in range(int(hours)):
            self.now += timedelta(hours=1)
            for c in self.containers.values():
                if c.status != "DELIVERED":
                    self.perceive(c)
                    new += self.act(c)
        return new

    # ---------- Reporting ----------
    def track(self, cid):
        c = self.containers.get(cid)
        if not c:
            return f"Container {cid} not found. Type 'list' to see all."
        lat, lon = c.position()
        where = (c.route[-1] if c.status == "DELIVERED"
                 else f"{c.route[c.leg]} -> {c.route[c.leg + 1]}")
        out = [f"Container : {c.cid} ({c.cargo})",
               f"Vessel    : {c.vessel}",
               f"Status    : {c.status}",
               f"Leg       : {where}",
               f"Position  : {lat:.2f}, {lon:.2f}",
               f"Remaining : {c.remaining_nm():.0f} nm"]
        if c.status != "DELIVERED":
            out.append(f"ETA       : {self.eta(c):%d-%b-%Y %H:%M}")
        if c.temperature is not None:
            out.append(f"Temp      : {c.temperature}C (target {c.reefer_target}C)")
        for problem, action in self.assess(c).values():
            out.append(f"WARNING   : {problem}. Suggested: {action}")
        out.append("History   : " + "; ".join(f"{t:%d-%b} {e}" for t, e in c.history))
        return "\n".join(out)

    def summary(self):
        rows = [f"{'CONTAINER':<13}{'CARGO':<13}{'DESTINATION':<12}{'STATUS':<12}ETA"]
        for c in self.containers.values():
            eta = "-" if c.status == "DELIVERED" else f"{self.eta(c):%d-%b %H:%M}"
            rows.append(f"{c.cid:<13}{c.cargo:<13}{c.route[-1]:<12}{c.status:<12}{eta}")
        return "\n".join(rows)

    # Natural-language interface (keyword based intent detection)
    def ask(self, text):
        t = text.strip().lower()
        found = re.search(r"[a-z]{4}\d{7}", t)
        if found:
            cid = found.group().upper()
            return self.track(cid) if is_valid_id(cid) else f"{cid} has a wrong check digit."
        if re.search(r"\b(next|advance|update)\b", t):
            num = re.search(r"\d+", t)
            hours = min(int(num.group()), 2000) if num else 24
            new = self.step(hours)
            return "\n".join([f"Advanced {hours} hours."] + (new or ["No new alerts."]))
        if re.search(r"\b(alerts?|problems?|delay(ed|s)?|late|risk)\b", t):
            current = [f"{c.cid}: {p} -> {a}" for c in self.containers.values()
                       for p, a in self.assess(c).values()]
            return "\n".join(current) or "No active problems."
        if re.search(r"\b(list|all|status|summary)\b", t):
            return self.summary()
        return "Try: list | alerts | next 48 | where is <container number> | exit"


def build_demo_agent():
    agent = TrackingAgent()
    for prefix, *details in [
        ("MSCU123456", "Electronics", "Ocean Star", ["Shanghai", "Singapore", "Colombo", "Mumbai"], 18, 14),
        ("MAEU765432", "Frozen Fish", "Blue Wave", ["Chennai", "Colombo", "Dubai"], 16, 10, -18.0),
        ("CMAU246810", "Textiles", "Sea Falcon", ["Mumbai", "Suez", "Rotterdam"], 17, 10),
    ]:
        agent.add(Container(make_id(prefix), *details))
    return agent


def main():
    agent = build_demo_agent()
    print("=== Container Tracking Agent (simulated data) ===")
    print(agent.summary())
    if "--demo" in sys.argv:
        first = next(iter(agent.containers))
        for q in ["next 96", f"where is {first}", "alerts", "next 600", "list"]:
            print(f"\nYou> {q}\n{agent.ask(q)}")
        return
    print("\nCommands: list | alerts | next 48 | where is <number> | exit")
    while True:
        try:
            q = input("\nYou> ")
        except (EOFError, KeyboardInterrupt):
            break
        if q.strip().lower() in ("exit", "quit"):
            break
        print(agent.ask(q))


if __name__ == "__main__":
    main()
