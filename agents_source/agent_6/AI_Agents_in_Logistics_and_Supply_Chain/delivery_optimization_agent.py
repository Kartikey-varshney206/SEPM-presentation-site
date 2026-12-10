from dataclasses import dataclass
from math import dist


@dataclass
class Delivery:
    id: str
    x: float          # km
    y: float          # km
    deadline: float   # hours from start


class DeliveryOptimizationAgent:
    """Orders deliveries nearest-first from the depot, computes ETAs, flags late ones."""

    def __init__(self, depot=(0, 0), speed_kmph=40.0):
        self.depot, self.speed = depot, speed_kmph

    def schedule(self, deliveries):
        pos, t, left, plan = self.depot, 0.0, list(deliveries), []
        while left:
            nxt = min(left, key=lambda d: dist(pos, (d.x, d.y)))
            t += dist(pos, (nxt.x, nxt.y)) / self.speed
            plan.append({"id": nxt.id, "eta_h": round(t, 3), "late": t > nxt.deadline})
            pos = (nxt.x, nxt.y)
            left.remove(nxt)
        return plan

    def plot(self, deliveries, plan, save_path=None):
        """Route map: numbered stops in visiting order, red = late."""
        import matplotlib.pyplot as plt
        pos = {d.id: (d.x, d.y) for d in deliveries}
        fig, ax = plt.subplots()
        path = [self.depot] + [pos[p["id"]] for p in plan]
        ax.plot(*zip(*path), "-", color="gray", zorder=1)
        ax.scatter(*self.depot, marker="s", s=120, color="black", label="depot", zorder=2)
        for n, p in enumerate(plan, 1):
            x, y = pos[p["id"]]
            ax.scatter(x, y, s=100, color="red" if p["late"] else "green", zorder=2)
            ax.annotate(f'{n}. {p["id"]} ({p["eta_h"]} h)', (x, y),
                        textcoords="offset points", xytext=(6, 6))
        ax.set(title="Delivery schedule (red = late)", xlabel="km", ylabel="km")
        ax.legend()
        fig.tight_layout()
        if save_path:
            fig.savefig(save_path)
        else:
            plt.show()
        return fig


if __name__ == "__main__":
    # Runs all ten agents; each output feeds the next. Needs the other nine files in this folder.
    import json
    from demand_forecasting_agent import DemandForecastingAgent
    from inventory_management_agent import InventoryManagementAgent
    from supply_chain_coordination_agent import SupplyChainCoordinationAgent
    from freight_management_agent import FreightManagementAgent
    from package_tracking_agent import PackageTrackingAgent
    from vehicle_allocation_agent import VehicleAllocationAgent
    from warehouse_management_agent import WarehouseManagementAgent
    from last_mile_delivery_agent import LastMileDeliveryAgent
    from fuel_cost_optimization_agent import FuelCostOptimizationAgent

    KG_PER_UNIT, KG_PER_SHIPMENT = 2, 50
    out = {}

    # 1. Demand forecast (next 7 days of shipments)
    history = [8, 9, 10, 11, 12, 13, 14, 9, 10, 11, 12, 13, 14, 15]  # starts Monday
    forecast = DemandForecastingAgent().forecast(history, 0, 7)
    out["forecast"] = forecast

    # 2. Inventory: forecast -> how much to reorder
    need = InventoryManagementAgent(lead_time_days=5).requirement(forecast, on_hand=50)
    out["inventory"] = need

    # 3-5. Reorder quantity -> supplier + transporter -> freight booking -> tracking
    if need["order_qty"] > 0:
        qty = need["order_qty"]
        out["sourcing"] = SupplyChainCoordinationAgent(
            {"S1": {"item": "widget", "price": 10, "lead_days": 5},
             "S2": {"item": "widget", "price": 12, "lead_days": 2}},
            {"T1": {"cost_per_unit": 1, "transit_days": 4},
             "T2": {"cost_per_unit": 3, "transit_days": 1}},
        ).plan("widget", qty, need_by_days=5)
        booking = FreightManagementAgent(
            {"cheap_slow": {"rate_per_kg_km": 0.001, "days_per_1000km": 5, "max_kg": 5000},
             "fast": {"rate_per_kg_km": 0.003, "days_per_1000km": 2, "max_kg": 5000}},
        ).book("INB-1", kg=qty * KG_PER_UNIT, km=300, max_days=5)
        out["freight"] = booking
        tracker = PackageTrackingAgent()
        tracker.log("INB-1", booking["state"], "supplier", 0)
        out["tracking"] = tracker.status("INB-1")

    # 6. Vehicles: forecast -> one outbound load per day
    loads = {f"day{i + 1}": units * KG_PER_SHIPMENT for i, units in enumerate(forecast)}
    out["vehicles"] = VehicleAllocationAgent({"van": 500, "mini": 1000, "truck": 5000}).allocate(loads)

    # 7. Warehouse slots and pick list
    warehouse = WarehouseManagementAgent({"s1": 5, "s2": 10, "s3": 20})
    warehouse.assign({"slow": 1, "fast": 50, "mid": 10})
    out["pick_list"] = warehouse.pick_list(["slow", "fast"])

    # 8-9. Delivery schedule -> the same stops go to last-mile courier routes
    stops = [Delivery("B", 20, 0, 0.4), Delivery("A", 10, 5, 1), Delivery("C", 5, -5, 1), Delivery("D", -8, 0, 1)]
    out["delivery_schedule"] = DeliveryOptimizationAgent().schedule(stops)
    out["last_mile"] = LastMileDeliveryAgent(couriers=2, capacity=2).plan([(d.id, d.x, d.y) for d in stops])

    # 10. Fuel: cheapest route for the trip
    out["fuel"] = FuelCostOptimizationAgent().cheapest_route(
        {"short_jam": {"km": 100, "traffic": 1.5}, "long_clear": {"km": 120, "traffic": 1.0}},
        km_per_litre=10, price_per_litre=100)

    print(json.dumps(out, indent=2))
