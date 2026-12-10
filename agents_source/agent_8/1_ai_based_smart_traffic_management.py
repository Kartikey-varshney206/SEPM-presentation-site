"""AI-Based Smart Traffic Management (Python, OpenCV, YOLO).
Signal controller that allocates green time from per-lane vehicle counts.
Vehicle counts are simulated; in the full project a YOLO detector supplies them."""
import random

class SmartTrafficAgent:
    def __init__(self, lanes=("North", "South", "East", "West"), cycle_s=120, min_green=10):
        self.lanes, self.cycle_s, self.min_green = list(lanes), cycle_s, min_green

    def detect_vehicles(self):
        # Placeholder for YOLO detection: returns vehicle count per lane.
        return {lane: random.randint(0, 40) for lane in self.lanes}

    def allocate_green(self, counts):
        total = sum(counts.values()) or 1
        spare = self.cycle_s - self.min_green * len(self.lanes)
        return {l: self.min_green + round(spare * c / total) for l, c in counts.items()}

    def run(self, cycles=3):
        for i in range(1, cycles + 1):
            counts = self.detect_vehicles()
            green = self.allocate_green(counts)
            print(f"Cycle {i}: " + ", ".join(f"{l}: {counts[l]} veh -> {green[l]}s green" for l in self.lanes))

if __name__ == "__main__":
    SmartTrafficAgent().run()
