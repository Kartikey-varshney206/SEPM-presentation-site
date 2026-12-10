class WarehouseManagementAgent:
    """Puts fast-moving items in slots nearest the dock; sorts pick lists by walking distance.
    One item per slot."""

    def __init__(self, slots):
        self.slots = slots        # {slot_id: distance_to_dock_m}
        self.location = {}        # {item: slot_id}

    def assign(self, picks_per_day):
        items = sorted(picks_per_day, key=picks_per_day.get, reverse=True)
        if len(items) > len(self.slots):
            raise ValueError("not enough slots")
        slot_ids = sorted(self.slots, key=self.slots.get)
        self.location = dict(zip(items, slot_ids))
        return self.location

    def pick_list(self, order_items):
        return sorted(order_items, key=lambda i: self.slots[self.location[i]])

    def plot(self, picks_per_day, save_path=None):
        """Picks per day for each item, nearest slot to the dock on the left."""
        import matplotlib.pyplot as plt
        items = sorted(self.location, key=lambda i: self.slots[self.location[i]])
        fig, ax = plt.subplots()
        ax.bar([f"{i}\n{self.location[i]} ({self.slots[self.location[i]]} m)" for i in items],
               [picks_per_day[i] for i in items])
        ax.set(title="Picks per day by distance from dock", ylabel="picks/day")
        fig.tight_layout()
        if save_path:
            fig.savefig(save_path)
        else:
            plt.show()
        return fig
