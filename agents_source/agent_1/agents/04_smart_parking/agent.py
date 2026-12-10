"""Smart Parking Agent - tracks slot occupancy, recommends and reserves spaces."""
import math
import time


class SmartParkingAgent:
    def __init__(self, hold_seconds=600):
        self.lots = {}  # lot_id -> dict(location, slots{slot_id: state})
        self.hold = hold_seconds

    def add_lot(self, lot_id, location, n_slots, price_per_hour=2.0):
        self.lots[lot_id] = {"loc": location, "price": price_per_hour,
                             "slots": {f"{lot_id}-{i+1}": {"state": "free", "until": 0} for i in range(n_slots)}}

    def sensor_update(self, lot_id, slot_id, occupied: bool):
        self.lots[lot_id]["slots"][slot_id]["state"] = "occupied" if occupied else "free"

    def _expire(self):
        now = time.time()
        for lot in self.lots.values():
            for s in lot["slots"].values():
                if s["state"] == "reserved" and s["until"] < now:
                    s["state"] = "free"

    def availability(self):
        self._expire()
        return {lid: sum(s["state"] == "free" for s in l["slots"].values()) for lid, l in self.lots.items()}

    def recommend(self, location, max_price=None):
        self._expire()
        best = None
        for lid, lot in self.lots.items():
            free = [sid for sid, s in lot["slots"].items() if s["state"] == "free"]
            if not free or (max_price and lot["price"] > max_price):
                continue
            dist = math.dist(location, lot["loc"])
            score = dist + lot["price"] * 0.5
            if best is None or score < best[0]:
                best = (score, lid, free[0], dist)
        return None if best is None else {"lot": best[1], "slot": best[2], "distance": round(best[3], 2)}

    def reserve(self, lot_id, slot_id):
        s = self.lots[lot_id]["slots"][slot_id]
        if s["state"] != "free":
            return False
        s["state"], s["until"] = "reserved", time.time() + self.hold
        return True


if __name__ == "__main__":
    p = SmartParkingAgent()
    p.add_lot("MALL", (2, 3), 3, 3.0)
    p.add_lot("CITY", (5, 1), 2, 1.5)
    p.sensor_update("MALL", "MALL-1", True)
    print("Availability:", p.availability())
    rec = p.recommend((1, 1))
    print("Recommended:", rec, "| reserved:", p.reserve(rec["lot"], rec["slot"]))
    print("Availability:", p.availability())
