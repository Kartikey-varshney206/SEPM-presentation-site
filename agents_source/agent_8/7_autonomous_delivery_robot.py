"""Autonomous Delivery Robot (ROS, Computer Vision).
Plans a collision-free path on a grid map with BFS and re-plans when an obstacle appears.
In the full project ROS navigation and a camera-based obstacle detector replace the simulation."""
from collections import deque
import random

class DeliveryRobot:
    def __init__(self, width=12, height=8, seed=7):
        self.w, self.h = width, height
        self.rnd = random.Random(seed)
        self.obstacles = {(self.rnd.randrange(width), self.rnd.randrange(height)) for _ in range(12)}
        self.pos, self.goal = (0, 0), (width - 1, height - 1)
        self.obstacles -= {self.pos, self.goal}

    def plan(self):
        queue, came = deque([self.pos]), {self.pos: None}
        while queue:
            cur = queue.popleft()
            if cur == self.goal:
                path = []
                while cur:
                    path.append(cur); cur = came[cur]
                return path[::-1]
            x, y = cur
            for nx, ny in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
                nxt = (nx, ny)
                if 0 <= nx < self.w and 0 <= ny < self.h and nxt not in self.obstacles and nxt not in came:
                    came[nxt] = cur
                    queue.append(nxt)
        return None

    def run(self):
        path = self.plan()
        if path is None:
            print("No path to goal"); return
        for step, cell in enumerate(path):
            self.pos = cell
            # Simulated camera detects a new obstacle ahead; re-plan
            if step == len(path) // 2:
                self.obstacles.add(path[min(step + 2, len(path) - 1)])
                path = self.plan() or path
                print(f"Obstacle detected, re-planned: {len(path)} cells remaining")
        print(f"Delivered at {self.goal} in {len(path)} steps")

if __name__ == "__main__":
    DeliveryRobot().run()
