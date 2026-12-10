"""AI-Based Fleet Optimization (Python, OR-Tools).
Assigns vehicles to delivery requests minimizing total distance.
Uses exact search for small fleets; OR-Tools can replace the solver for large ones."""
import itertools, random

class FleetAgent:
    def __init__(self, n_vehicles=4, n_requests=4, seed=None):
        rnd = random.Random(seed)
        self.vehicles = [(rnd.uniform(0, 50), rnd.uniform(0, 50)) for _ in range(n_vehicles)]
        self.requests = [(rnd.uniform(0, 50), rnd.uniform(0, 50)) for _ in range(n_requests)]

    @staticmethod
    def dist(a, b):
        return ((a[0]-b[0])**2 + (a[1]-b[1])**2) ** 0.5

    def optimize(self):
        best, best_cost = None, float("inf")
        for perm in itertools.permutations(range(len(self.vehicles)), len(self.requests)):
            cost = sum(self.dist(self.vehicles[v], self.requests[r]) for r, v in enumerate(perm))
            if cost < best_cost:
                best, best_cost = perm, cost
        return best, best_cost

    def run(self):
        assign, cost = self.optimize()
        for r, v in enumerate(assign):
            print(f"Request {r} -> Vehicle {v} ({self.dist(self.vehicles[v], self.requests[r]):.1f} km)")
        print(f"Total distance: {cost:.1f} km")

if __name__ == "__main__":
    FleetAgent(seed=42).run()
