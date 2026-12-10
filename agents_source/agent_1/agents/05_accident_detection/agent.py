"""Accident Detection Agent - detects crashes from accelerometer and speed data."""
from dataclasses import dataclass
from collections import deque


@dataclass
class Sample:
    t: float
    accel_g: float       # magnitude of acceleration in g
    speed_kmh: float
    airbag: bool = False
    rollover: bool = False


class AccidentDetectionAgent:
    def __init__(self, impact_g=4.0, speed_drop_kmh=30, window_s=2.0):
        self.impact_g, self.speed_drop, self.window = impact_g, speed_drop_kmh, window_s
        self.buf = deque()

    def process(self, s: Sample):
        self.buf.append(s)
        while self.buf and s.t - self.buf[0].t > self.window:
            self.buf.popleft()
        drop = max(x.speed_kmh for x in self.buf) - s.speed_kmh
        peak = max(x.accel_g for x in self.buf)
        score = (peak >= self.impact_g) + (drop >= self.speed_drop) + s.airbag + 2 * s.rollover
        if score < 2:
            return None
        severity = "CRITICAL" if (s.airbag or s.rollover or peak > 8) else "MAJOR" if peak > 6 else "MINOR"
        return {"event": "ACCIDENT", "time": s.t, "severity": severity, "peak_g": peak,
                "speed_drop_kmh": round(drop, 1),
                "action": "notify emergency services" if severity != "MINOR" else "alert driver / ask for confirmation"}


if __name__ == "__main__":
    agent = AccidentDetectionAgent()
    stream = [Sample(0.0, 0.3, 80), Sample(0.5, 0.4, 80), Sample(1.0, 7.5, 40),
              Sample(1.2, 9.0, 5, airbag=True), Sample(1.5, 0.2, 0)]
    for s in stream:
        out = agent.process(s)
        print(s.t, "->", out or "normal")
