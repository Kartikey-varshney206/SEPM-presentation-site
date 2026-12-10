"""Smart Parking Management (YOLO, IoT).
Tracks slot occupancy from IoT sensors and directs drivers to the nearest free slot.
Occupancy is simulated; a YOLO detector or IoT sensors supply it in the full project."""
import random

class ParkingAgent:
    def __init__(self, slots=20, seed=3):
        self.rnd = random.Random(seed)
        self.occupied = [self.rnd.random() < 0.6 for _ in range(slots)]

    def update_from_sensors(self):
        # Simulated IoT update: each slot may change state
        self.occupied = [(not o) if self.rnd.random() < 0.1 else o for o in self.occupied]

    def nearest_free(self, entrance=0):
        free = [i for i, o in enumerate(self.occupied) if not o]
        return min(free, key=lambda i: abs(i - entrance)) if free else None

    def run(self, rounds=3):
        for r in range(rounds):
            self.update_from_sensors()
            free = sum(not o for o in self.occupied)
            slot = self.nearest_free()
            print(f"Round {r}: {free}/{len(self.occupied)} free -> " + (f"guide to slot {slot}" if slot is not None else "parking full"))

if __name__ == "__main__":
    ParkingAgent().run()
