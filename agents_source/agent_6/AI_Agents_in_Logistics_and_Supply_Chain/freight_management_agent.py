class FreightManagementAgent:
    """Books the cheapest carrier that fits weight and deadline, then tracks movement."""

    STATES = ["booked", "picked_up", "in_transit", "delivered"]

    def __init__(self, carriers):
        # {name: {"rate_per_kg_km": float, "days_per_1000km": float, "max_kg": float}}
        self.carriers = carriers
        self.shipments = {}

    def book(self, shipment_id, kg, km, max_days):
        options = []
        for name, c in self.carriers.items():
            days = km / 1000 * c["days_per_1000km"]
            if kg <= c["max_kg"] and days <= max_days:
                options.append((kg * km * c["rate_per_kg_km"], name, days))
        if not options:
            raise ValueError("no carrier fits")
        cost, name, days = min(options)
        self.shipments[shipment_id] = {"carrier": name, "cost": round(cost, 2),
                                       "days": round(days, 2), "state": self.STATES[0]}
        return self.shipments[shipment_id]

    def advance(self, shipment_id):
        s = self.shipments[shipment_id]
        i = self.STATES.index(s["state"])
        if i < len(self.STATES) - 1:
            s["state"] = self.STATES[i + 1]
        return s["state"]

    def plot(self, kg, km, max_days, save_path=None):
        """Cost per carrier for a shipment; grey = cannot meet weight or deadline."""
        import matplotlib.pyplot as plt
        labels, costs, colors = [], [], []
        for name, c in self.carriers.items():
            days = km / 1000 * c["days_per_1000km"]
            ok = kg <= c["max_kg"] and days <= max_days
            labels.append(f"{name}\n{days:.1f} days")
            costs.append(kg * km * c["rate_per_kg_km"])
            colors.append("tab:green" if ok else "lightgray")
        fig, ax = plt.subplots()
        ax.bar(labels, costs, color=colors)
        ax.set(title="Carrier cost (grey = not feasible)", ylabel="cost")
        fig.tight_layout()
        if save_path:
            fig.savefig(save_path)
        else:
            plt.show()
        return fig
