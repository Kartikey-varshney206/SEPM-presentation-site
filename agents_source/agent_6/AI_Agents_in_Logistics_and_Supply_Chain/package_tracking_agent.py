class PackageTrackingAgent:
    """Keeps a per-parcel event log; reports latest status and flags stalled parcels."""

    def __init__(self):
        self.events = {}  # {parcel_id: [(time_h, status, location)]}

    def log(self, parcel_id, status, location, time_h):
        self.events.setdefault(parcel_id, []).append((time_h, status, location))

    def status(self, parcel_id):
        t, status, loc = max(self.events[parcel_id])
        return {"status": status, "location": loc, "updated_h": t}

    def is_delayed(self, parcel_id, now_h, max_idle_h=24):
        s = self.status(parcel_id)
        return s["status"] != "delivered" and now_h - s["updated_h"] > max_idle_h

    def plot(self, parcel_id, save_path=None):
        """Status of one parcel over time, labelled with location."""
        import matplotlib.pyplot as plt
        events = sorted(self.events[parcel_id])
        statuses = list(dict.fromkeys(e[1] for e in events))
        times, steps = [e[0] for e in events], [statuses.index(e[1]) for e in events]
        fig, ax = plt.subplots()
        ax.step(times, steps, where="post", marker="o")
        for t, s, e in zip(times, steps, events):
            ax.annotate(e[2], (t, s), textcoords="offset points", xytext=(5, 5))
        ax.set_yticks(range(len(statuses)), statuses)
        ax.set(title=f"Parcel {parcel_id}", xlabel="hours")
        fig.tight_layout()
        if save_path:
            fig.savefig(save_path)
        else:
            plt.show()
        return fig
