"""
AGENT 7 - Energy Management Agent
Responsibility: Optimizes fuel and EV charging.

What it does:
  * Monitors the battery of every electric vehicle.
  * Sends EVs below 25% to charge - picking the station with the lowest
    (driving time + expected queue waiting time).
  * Opportunistic smart charging: when the fleet is quiet and electricity is not
    at peak price, EVs below 45% top up so they are ready for the next peak.
  * Controls the chargers (50 kW, 2 ports each), queues, charging to 90%.
  * Feasibility check service for the Fleet agent: "can this EV complete this
    trip and still keep a safe reserve?"
  * Tracks energy (kWh), fuel (litres), electricity cost (time-of-day tariff)
    and CO2 avoided by using EVs instead of petrol cars.

Services  : energy.can_serve(vehicle, km)
Listens to: vehicle.arrived
Publishes : energy.charge_scheduled, energy.charge_completed, energy.update

Run alone :  python -m agents.agent7_energy_management
"""
from core.base_agent import BaseAgent


class EnergyManagementAgent(BaseAgent):
    name = "EnergyManagement"
    role = "Optimizes fuel and EV charging"

    LOW = 25.0
    CRITICAL = 12.0
    OPPORTUNISTIC = 45.0
    TARGET = 90.0
    RESERVE = 10.0
    CHARGE_EFFICIENCY = 0.92
    CO2_PER_LITRE = 2.31          # kg CO2 per litre of petrol
    CO2_PER_KWH = 0.71            # kg CO2 per kWh (Indian grid average)
    ICE_L_PER_KM = 0.075

    def setup(self):
        self.scheduled = 0
        self.completed = 0
        self.refused = 0
        self.bus.register_service("energy.can_serve", self.can_serve)
        self.bus.subscribe("vehicle.arrived", self._on_arrival)

    # ----------------------------------------------------------- tariff
    def tariff(self):
        """Time-of-day electricity price in INR per kWh."""
        h = self.world.minute_of_day // 60
        if 17 <= h < 22:
            return "PEAK", 12.0
        if h >= 22 or h < 6:
            return "OFF_PEAK", 6.0
        return "NORMAL", 9.0

    # ---------------------------------------------------------- service
    def can_serve(self, vehicle, km):
        if not vehicle.is_ev:
            return True
        needed = km * vehicle.kwh_per_km / vehicle.battery_kwh * 100 * 1.15   # 15% safety margin
        ok = vehicle.battery_pct - needed >= self.RESERVE
        if not ok:
            self.refused += 1
        return ok

    # ------------------------------------------------------------- loop
    def step(self):
        w = self.world
        period, price = self.tariff()
        evs = [v for v in w.vehicles.values() if v.is_ev]
        free = [v for v in w.vehicles.values() if v.state in ("IDLE", "REPOSITIONING")]
        idle_share = len(free) / len(w.vehicles)

        # 1) decide who needs to charge
        for v in evs:
            if v.state not in ("IDLE", "REPOSITIONING"):
                continue
            if v.battery_pct < self.LOW:
                priority, reason = 3, "low battery"
            elif v.battery_pct < self.OPPORTUNISTIC and idle_share > 0.4 and period != "PEAK":
                priority, reason = 1, "smart top-up while demand is low"
            else:
                continue
            self._send_to_charge(v, priority, reason)

        # 2) run the chargers
        for st in w.stations.values():
            for vid in list(st.charging):
                v = w.vehicles[vid]
                kwh = st.power_kw / 60.0 * self.CHARGE_EFFICIENCY
                kwh = min(kwh, (100 - v.battery_pct) / 100 * v.battery_kwh)
                v.battery_pct = min(100.0, v.battery_pct + kwh / v.battery_kwh * 100)
                st.energy_delivered_kwh += kwh
                st.cost_inr += kwh * price
                if v.battery_pct >= self.TARGET:
                    st.charging.remove(vid)
                    v.state, v.target_station = "IDLE", None
                    self.completed += 1
                    self.bus.request("decision.release", vid=vid, owner=self.name)
                    self.publish("energy.charge_completed", vehicle=vid, station=st.sid,
                                 battery_pct=round(v.battery_pct, 1))
                    self.note(f"{vid} charged to {v.battery_pct:.0f}% at {st.sid}")
            while st.queue and len(st.charging) < st.ports:
                vid = st.queue.pop(0)
                st.charging.append(vid)
                w.vehicles[vid].state = "CHARGING"

        # 3) report
        ev_km = sum(v.odometer_km for v in evs)
        ev_kwh = sum(v.energy_kwh for v in evs)
        fuel = sum(v.fuel_l for v in w.vehicles.values() if not v.is_ev)
        co2_avoided = ev_km * self.ICE_L_PER_KM * self.CO2_PER_LITRE - ev_kwh * self.CO2_PER_KWH
        avg_batt = sum(v.battery_pct for v in evs) / len(evs) if evs else 0
        self.metrics.update({
            "avg_ev_battery_pct": round(avg_batt, 1),
            "evs_below_25pct": sum(1 for v in evs if v.battery_pct < self.LOW),
            "charging_now/queued": f"{sum(len(s.charging) for s in w.stations.values())}/"
                                   f"{sum(len(s.queue) for s in w.stations.values())}",
            "charge_sessions_scheduled": self.scheduled,
            "charge_sessions_completed": self.completed,
            "trips_refused_low_battery": self.refused,
            "grid_energy_delivered_kwh": round(sum(s.energy_delivered_kwh for s in w.stations.values()), 1),
            "charging_cost_inr": round(sum(s.cost_inr for s in w.stations.values()), 1),
            "ice_fuel_used_litres": round(fuel, 2),
            "co2_avoided_kg": round(co2_avoided, 2),
            "tariff": f"{period} Rs{price}/kWh",
        })
        self.publish("energy.update", avg_battery=round(avg_batt, 1),
                     co2_avoided_kg=round(co2_avoided, 2), tariff=period)

    def _send_to_charge(self, v, priority, reason):
        w = self.world
        best = None
        for st in w.stations.values():
            route, plan = self.route_for(v, st.node)
            if route is None:
                continue
            avg_session = 15.0
            wait = max(0, len(st.charging) + len(st.queue) - st.ports + 1) * avg_session / st.ports
            score = plan["eta_min"] + wait
            if best is None or score < best[0]:
                best = (score, st, route, plan, wait)
        if best is None:
            return
        if not self.bus.request("decision.claim", vid=v.vid, owner=self.name, task="CHARGE", priority=priority):
            return
        _, st, route, plan, wait = best
        v.route, v.state, v.target_station = route, "TO_CHARGE", st.sid
        self.scheduled += 1
        self.publish("energy.charge_scheduled", vehicle=v.vid, station=st.sid,
                     battery_pct=round(v.battery_pct, 1), reason=reason)
        self.note(f"{v.vid} ({v.battery_pct:.0f}%) -> {st.sid}: {reason}; drive {plan['eta_min']:.1f} min, "
                  f"expected wait {wait:.0f} min")
        if not v.route:
            self._plug_in(v)

    def _on_arrival(self, msg):
        v = self.world.vehicles[msg.payload["vid"]]
        if v.state == "TO_CHARGE":
            self._plug_in(v)

    def _plug_in(self, v):
        st = self.world.stations[v.target_station]
        st.sessions += 1
        if len(st.charging) < st.ports:
            st.charging.append(v.vid)
            v.state = "CHARGING"
        else:
            st.queue.append(v.vid)
            v.state = "WAITING_CHARGE"


def demo():
    from core.simulation import TransportSystem
    system = TransportSystem(seed=6)
    for v in list(system.world.vehicles.values())[:4]:
        if v.is_ev:
            v.battery_pct = 15.0
    print("  >> 4 EVs start with only 15% battery")
    system.run(80)
    system.energy.print_report(last_logs=14)
    print("\n  Charging stations:")
    for st in system.world.stations.values():
        print(f"    {st.sid} at {system.world.city.label(st.node)}: sessions={st.sessions} "
              f"energy={st.energy_delivered_kwh:.1f} kWh cost=Rs{st.cost_inr:.0f}")


if __name__ == "__main__":
    demo()
