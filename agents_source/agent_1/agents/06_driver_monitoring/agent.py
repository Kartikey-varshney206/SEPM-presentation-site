"""Driver Monitoring Agent - fatigue (PERCLOS, yawns) and distraction (gaze, phone) detection."""
from collections import deque
from dataclasses import dataclass


@dataclass
class Frame:
    t: float
    eye_aspect_ratio: float   # ~0.3 open, <0.2 closed
    mouth_open_ratio: float   # >0.6 ~ yawn
    head_yaw_deg: float       # 0 = facing road
    phone_in_hand: bool = False


class DriverMonitoringAgent:
    def __init__(self, ear_closed=0.2, window_s=60, perclos_limit=0.25, off_road_s=2.0, yaw_limit=30):
        self.ear_closed, self.window = ear_closed, window_s
        self.perclos_limit, self.off_road_s, self.yaw_limit = perclos_limit, off_road_s, yaw_limit
        self.frames, self.off_road_start, self.yawns, self._yawning = deque(), None, deque(), False

    def process(self, f: Frame):
        alerts = []
        self.frames.append(f)
        while self.frames and f.t - self.frames[0].t > self.window:
            self.frames.popleft()
        closed = sum(x.eye_aspect_ratio < self.ear_closed for x in self.frames) / len(self.frames)
        if len(self.frames) > 10 and closed > self.perclos_limit:
            alerts.append(f"DROWSY: eyes closed {closed:.0%} of last {self.window}s")
        # yawn counting
        if f.mouth_open_ratio > 0.6 and not self._yawning:
            self._yawning = True
            self.yawns.append(f.t)
        elif f.mouth_open_ratio <= 0.6:
            self._yawning = False
        while self.yawns and f.t - self.yawns[0] > 300:
            self.yawns.popleft()
        if len(self.yawns) >= 3:
            alerts.append("FATIGUE: frequent yawning")
        # distraction
        if abs(f.head_yaw_deg) > self.yaw_limit or f.phone_in_hand:
            self.off_road_start = self.off_road_start or f.t
            if f.t - self.off_road_start >= self.off_road_s:
                alerts.append("DISTRACTED: eyes off road" + (" (phone)" if f.phone_in_hand else ""))
        else:
            self.off_road_start = None
        return alerts


if __name__ == "__main__":
    agent = DriverMonitoringAgent(window_s=10)
    for i in range(40):
        t = i * 0.5
        frame = Frame(t, 0.15 if 5 <= t <= 15 else 0.3, 0.2, 45 if 15 < t <= 19 else 0, phone_in_hand=False)
        a = agent.process(frame)
        if a:
            print(f"t={t:4.1f}s", a)
