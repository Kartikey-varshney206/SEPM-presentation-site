"""AI-Based Railway Track Defect Detection (CNN, Computer Vision).
Flags defects where a track-sensor signal deviates strongly from its normal baseline.
A CNN on track images replaces the statistical check in the full project."""
import random, statistics

class TrackDefectAgent:
    def __init__(self, z_threshold=3.0):
        self.z = z_threshold

    def simulate_segment(self, n=200, defect=False):
        signal = [random.gauss(0, 1) for _ in range(n)]
        if defect:
            start = random.randrange(n - 20)
            for i in range(start, start + 15):
                signal[i] += random.uniform(5, 8)   # simulated crack/gap signature
        return signal

    def detect(self, signal):
        mu, sd = statistics.mean(signal), statistics.pstdev(signal)
        return [i for i, v in enumerate(signal) if sd and abs(v - mu) / sd > self.z]

    def run(self, segments=6):
        for s in range(segments):
            hits = self.detect(self.simulate_segment(defect=(s % 3 == 0)))
            status = f"DEFECT at samples {hits[0]}..{hits[-1]}" if hits else "clear"
            print(f"Segment {s}: {status}")

if __name__ == "__main__":
    TrackDefectAgent().run()
