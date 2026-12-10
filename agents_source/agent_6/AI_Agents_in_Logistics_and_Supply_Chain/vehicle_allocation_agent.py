class VehicleAllocationAgent:
    """Assigns each load to the smallest free vehicle that fits it (one load per vehicle).
    Biggest loads are placed first."""

    def __init__(self, vehicles):
        self.vehicles = vehicles  # {vehicle_id: capacity_kg}

    def allocate(self, demands):  # demands: {demand_id: kg}
        free = dict(self.vehicles)
        allocation, unallocated = {}, []
        for d, kg in sorted(demands.items(), key=lambda x: x[1], reverse=True):
            fits = [v for v, cap in free.items() if cap >= kg]
            if not fits:
                unallocated.append(d)
                continue
            v = min(fits, key=free.get)
            allocation[d] = v
            del free[v]
        return {"allocation": allocation, "unallocated": unallocated}

    def plot(self, demands, result, save_path=None):
        """Each vehicle's capacity (grey) with its allocated load (blue)."""
        import matplotlib.pyplot as plt
        ids = list(self.vehicles)
        load = {v: demands[d] for d, v in result["allocation"].items()}
        fig, ax = plt.subplots()
        ax.bar(ids, [self.vehicles[v] for v in ids], color="lightgray", label="capacity")
        ax.bar(ids, [load.get(v, 0) for v in ids], width=0.5, color="tab:blue", label="load")
        note = f" | unallocated: {', '.join(result['unallocated'])}" if result["unallocated"] else ""
        ax.set(title="Vehicle allocation" + note, ylabel="kg")
        ax.legend()
        fig.tight_layout()
        if save_path:
            fig.savefig(save_path)
        else:
            plt.show()
        return fig
