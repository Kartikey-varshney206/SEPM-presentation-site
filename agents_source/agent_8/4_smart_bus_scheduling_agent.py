"""Smart Bus Scheduling Agent (Python, Reinforcement Learning).
Tabular Q-learning chooses a dispatch headway (minutes) for each hour from simulated demand."""
import random

HEADWAYS = [5, 10, 15, 20]          # actions: minutes between buses
HOURS = range(24)

def demand(hour):
    # Simulated passenger demand, peaking in the morning and evening
    peak = 1.0 if hour in (7, 8, 9, 17, 18, 19) else 0.3
    return peak * 200 + random.randint(-20, 20)

def reward(headway, pax):
    buses_per_hour = 60 / headway
    capacity = buses_per_hour * 60
    unmet = max(0, pax - capacity)
    return -unmet - 0.5 * buses_per_hour   # penalize unmet demand and operating cost

class BusSchedulingAgent:
    def __init__(self, alpha=0.1, gamma=0.0, eps=0.2):
        self.q = {(h, a): 0.0 for h in HOURS for a in range(len(HEADWAYS))}
        self.alpha, self.gamma, self.eps = alpha, gamma, eps

    def choose(self, hour):
        if random.random() < self.eps:
            return random.randrange(len(HEADWAYS))
        return max(range(len(HEADWAYS)), key=lambda a: self.q[(hour, a)])

    def train(self, episodes=300):
        for _ in range(episodes):
            for h in HOURS:
                a = self.choose(h)
                r = reward(HEADWAYS[a], demand(h))
                self.q[(h, a)] += self.alpha * (r - self.q[(h, a)])

    def run(self):
        self.train()
        for h in HOURS:
            a = max(range(len(HEADWAYS)), key=lambda x: self.q[(h, x)])
            print(f"{h:02d}:00  headway {HEADWAYS[a]} min")

if __name__ == "__main__":
    BusSchedulingAgent().run()
