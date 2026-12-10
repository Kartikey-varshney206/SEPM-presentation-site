class DemandForecastingAgent:
    """Forecasts transportation demand as the average of the same weekday in history.
    Falls back to the overall mean if a weekday has no history."""

    def forecast(self, history, first_weekday, days):
        """history: daily shipment counts, oldest first. first_weekday: 0=Mon of history[0]."""
        overall = sum(history) / len(history)
        by_day = {}
        for i, v in enumerate(history):
            by_day.setdefault((first_weekday + i) % 7, []).append(v)
        out = []
        for k in range(days):
            wd = (first_weekday + len(history) + k) % 7
            vals = by_day.get(wd)
            out.append(round(sum(vals) / len(vals) if vals else overall, 2))
        return out

    def plot(self, history, first_weekday, days, save_path=None):
        """History and forecast on one timeline."""
        import matplotlib.pyplot as plt
        n = len(history)
        fig, ax = plt.subplots()
        ax.plot(range(1, n + 1), history, "o-", label="history")
        ax.plot(range(n + 1, n + days + 1), self.forecast(history, first_weekday, days),
                "o--", color="red", label="forecast")
        ax.set(title="Transportation demand forecast", xlabel="day", ylabel="shipments")
        ax.legend()
        fig.tight_layout()
        if save_path:
            fig.savefig(save_path)
        else:
            plt.show()
        return fig
