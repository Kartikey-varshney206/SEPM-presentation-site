from math import atan2, ceil, dist


class LastMileDeliveryAgent:
    """Splits parcels among couriers by angle around the hub (sweep), then orders
    each courier's stops nearest-first."""

    def __init__(self, hub=(0, 0), couriers=2, capacity=10):
        self.hub, self.couriers, self.capacity = hub, couriers, capacity

    def plan(self, parcels):  # parcels: [(id, x, y)]
        size = ceil(len(parcels) / self.couriers)
        if size > self.capacity:
            raise ValueError("couriers cannot carry all parcels")
        hx, hy = self.hub
        swept = sorted(parcels, key=lambda p: atan2(p[2] - hy, p[1] - hx))
        routes = []
        for i in range(0, len(swept), size):
            left, pos, route = swept[i:i + size], self.hub, []
            while left:
                nxt = min(left, key=lambda p: dist(pos, (p[1], p[2])))
                route.append(nxt[0])
                pos = (nxt[1], nxt[2])
                left.remove(nxt)
            routes.append(route)
        return routes

    def plot(self, parcels, routes, save_path=None):
        """Map of each courier's route from the hub."""
        import matplotlib.pyplot as plt
        pos = {p[0]: (p[1], p[2]) for p in parcels}
        fig, ax = plt.subplots()
        ax.scatter(*self.hub, marker="s", s=120, color="black", label="hub", zorder=3)
        for k, route in enumerate(routes, 1):
            ax.plot(*zip(*([self.hub] + [pos[i] for i in route])), "o-", label=f"courier {k}")
            for i in route:
                ax.annotate(i, pos[i], textcoords="offset points", xytext=(5, 5))
        ax.set(title="Last-mile routes", xlabel="km", ylabel="km")
        ax.legend()
        fig.tight_layout()
        if save_path:
            fig.savefig(save_path)
        else:
            plt.show()
        return fig
