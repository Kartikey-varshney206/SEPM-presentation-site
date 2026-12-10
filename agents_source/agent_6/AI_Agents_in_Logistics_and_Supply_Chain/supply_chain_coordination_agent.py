class SupplyChainCoordinationAgent:
    """Picks the cheapest supplier + transporter pair that delivers by the need-by day."""

    def __init__(self, suppliers, transporters):
        # suppliers: {name: {"item": str, "price": float, "lead_days": float}}
        # transporters: {name: {"cost_per_unit": float, "transit_days": float}}
        self.suppliers, self.transporters = suppliers, transporters

    def plan(self, item, qty, need_by_days):
        options = []
        for sn, s in self.suppliers.items():
            if s["item"] != item:
                continue
            for tn, t in self.transporters.items():
                days = s["lead_days"] + t["transit_days"]
                if days <= need_by_days:
                    options.append(((s["price"] + t["cost_per_unit"]) * qty, sn, tn, days))
        if not options:
            raise ValueError("no supplier/transporter combination meets the date")
        cost, sn, tn, days = min(options)
        return {"supplier": sn, "transporter": tn, "total_cost": round(cost, 2), "days": days}

    def plot(self, item, qty, need_by_days, save_path=None):
        """Total cost of every supplier + transporter pair; grey = misses the date."""
        import matplotlib.pyplot as plt
        labels, costs, colors = [], [], []
        for sn, s in self.suppliers.items():
            if s["item"] != item:
                continue
            for tn, t in self.transporters.items():
                days = s["lead_days"] + t["transit_days"]
                labels.append(f"{sn}+{tn}\n{days} days")
                costs.append((s["price"] + t["cost_per_unit"]) * qty)
                colors.append("tab:green" if days <= need_by_days else "lightgray")
        fig, ax = plt.subplots()
        ax.bar(labels, costs, color=colors)
        ax.set(title=f"Sourcing options, need within {need_by_days} days (grey = too late)",
               ylabel="total cost")
        fig.tight_layout()
        if save_path:
            fig.savefig(save_path)
        else:
            plt.show()
        return fig
