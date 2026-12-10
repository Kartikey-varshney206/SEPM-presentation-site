"""Intelligent Accident Detection (CNN, Computer Vision).
Flags an accident when a tracked vehicle stops abruptly and a nearby vehicle also stops.
Tracks are simulated; a CNN would supply the detections in the full project."""
import random

class AccidentDetectionAgent:
    def __init__(self, stop_speed=2.0, proximity_m=10.0):
        self.stop_speed, self.proximity_m = stop_speed, proximity_m

    def simulate_frame(self, n=6):
        return [{"id": i, "x": random.uniform(0, 200), "speed": random.choice([random.uniform(30, 90), random.uniform(0, 1)])} for i in range(n)]

    def detect(self, vehicles):
        stopped = [v for v in vehicles if v["speed"] < self.stop_speed]
        events = []
        for a in stopped:
            for b in stopped:
                if a["id"] < b["id"] and abs(a["x"] - b["x"]) < self.proximity_m:
                    events.append((a["id"], b["id"]))
        return events

    def run(self, frames=5):
        for f in range(frames):
            events = self.detect(self.simulate_frame())
            status = f"ACCIDENT between vehicles {events}" if events else "no accident"
            print(f"Frame {f}: {status}")

if __name__ == "__main__":
    AccidentDetectionAgent().run()
