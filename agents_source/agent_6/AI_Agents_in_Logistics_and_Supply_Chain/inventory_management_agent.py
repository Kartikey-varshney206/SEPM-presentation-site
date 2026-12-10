from math import ceil


class InventoryManagementAgent:
    """Predicts inventory requirement from average daily sales (reorder-point method)."""

    def __init__(self, lead_time_days, safety_days=2, cover_days=14):
        self.lead, self.safety, self.cover = lead_time_days, safety_days, cover_days

    def requirement(self, daily_sales, on_hand):
        avg = sum(daily_sales) / len(daily_sales)
        reorder_point = avg * (self.lead + self.safety)
        qty = 0
        if on_hand <= reorder_point:
            qty = max(0, ceil(avg * (self.lead + self.cover) - on_hand))
        return {"avg_daily": round(avg, 2), "reorder_point": round(reorder_point, 2), "order_qty": qty}

    def plot(self, daily_sales, on_hand, days=20, save_path=None):
        """Stock level if nothing is ordered, against the reorder point."""
        import matplotlib.pyplot as plt
        r = self.requirement(daily_sales, on_hand)
        stock = [max(0, on_hand - r["avg_daily"] * d) for d in range(days + 1)]
        fig, ax = plt.subplots()
        ax.plot(range(days + 1), stock, label="stock if no order")
        ax.axhline(r["reorder_point"], color="orange", linestyle="--", label="reorder point")
        title = f"Order {r['order_qty']} units now" if r["order_qty"] else "No order needed"
        ax.set(title=title, xlabel="day", ylabel="units")
        ax.legend()
        fig.tight_layout()
        if save_path:
            fig.savefig(save_path)
        else:
            plt.show()
        return fig
