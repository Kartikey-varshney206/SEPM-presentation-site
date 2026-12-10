"""AI-Based Driver Drowsiness Detection (OpenCV, Deep Learning).
Uses the Eye Aspect Ratio (EAR) over consecutive frames to detect drowsiness.
Eye landmarks are simulated; OpenCV + a face-landmark model supply them in the full project."""
import random

EAR_THRESHOLD = 0.21
CONSEC_FRAMES = 15

def eye_aspect_ratio(eye):
    # eye: six (x, y) points p1..p6 as in the standard EAR formula
    p1, p2, p3, p4, p5, p6 = eye
    d = lambda a, b: ((a[0]-b[0])**2 + (a[1]-b[1])**2) ** 0.5
    return (d(p2, p6) + d(p3, p5)) / (2.0 * d(p1, p4))

def simulated_eye(openness):
    # Open eye ~0.3 EAR, closed ~0.05 EAR
    h = 0.3 * openness
    return [(0, 0), (1, h), (2, h), (3, 0), (2, -h), (1, -h)]

class DrowsinessAgent:
    def __init__(self):
        self.counter = 0

    def process_frame(self, openness):
        ear = eye_aspect_ratio(simulated_eye(openness))
        self.counter = self.counter + 1 if ear < EAR_THRESHOLD else 0
        return ear, self.counter >= CONSEC_FRAMES

    def run(self, frames=60):
        for f in range(frames):
            openness = random.choice([1.0] * 8 + [0.15])   # occasional eye closure
            ear, alert = self.process_frame(openness)
            if alert:
                print(f"Frame {f}: DROWSINESS ALERT (EAR={ear:.3f})")

if __name__ == "__main__":
    DrowsinessAgent().run()
