class FuelCostOptimizationAgent:
    """Chooses the route with the lowest fuel cost.
    Traffic is a multiplier (>=1) on fuel burned over the route's distance."""

    def cheapest_route(self, routes, km_per_litre, price_per_litre):
        # routes: {name: {"km": float, "traffic": float}}
        costs = {n: r["km"] * r["traffic"] / km_per_litre * price_per_litre
                 for n, r in routes.items()}
        best = min(costs, key=costs.get)
        return {"route": best, "fuel_cost": round(costs[best], 2),
                "all_costs": {n: round(c, 2) for n, c in costs.items()}}

    def plot(self, result, save_path=None):
        """Fuel cost per route (pass the result of cheapest_route); cheapest in green."""
        import matplotlib.pyplot as plt
        costs = result["all_costs"]
        fig, ax = plt.subplots()
        ax.bar(list(costs), list(costs.values()),
               color=["tab:green" if n == result["route"] else "lightgray" for n in costs])
        ax.set(title="Fuel cost by route", ylabel="cost")
        fig.tight_layout()
        if save_path:
            fig.savefig(save_path)
        else:
            plt.show()
        return fig
