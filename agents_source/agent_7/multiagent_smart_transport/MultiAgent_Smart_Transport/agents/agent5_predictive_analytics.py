"""
AGENT 5 - Predictive Analytics Agent
Responsibility: Predicts future demand.

Model: Holt's linear exponential smoothing (level + trend), implemented from
scratch - one model per city zone plus one for the whole city.

    level_t = a * y_t + (1 - a) * (level_{t-1} + trend_{t-1})
    trend_t = b * (level_t - level_{t-1}) + (1 - b) * trend_{t-1}
    forecast_{t+h} = level_t + h * trend_t

Every 5 minutes it:
  * updates the models with the observed ride requests,
  * forecasts demand for the next 5 minutes per zone,
  * measures its own accuracy (MAE) against what actually happened,
  * detects demand surges (forecast > 1.6 x long-run average).

Publishes : demand.forecast  (used by Fleet Coordination for rebalancing and
            by Decision-Making for policy)

Run alone :  python -m agents.agent5_predictive_analytics
"""
from collections import deque

from core.base_agent import BaseAgent


class HoltForecaster:
    def __init__(self, alpha=0.4, beta=0.15):
        self.alpha, self.beta = alpha, beta
        self.level = None
        self.trend = 0.0
        self.n = 0

    def update(self, y):
        self.n += 1
        if self.level is None:
            self.level = float(y)
            return
        prev = self.level
        self.level = self.alpha * y + (1 - self.alpha) * (self.level + self.trend)
        self.trend = self.beta * (self.level - prev) + (1 - self.beta) * self.trend

    def forecast(self, h=1):
        if self.level is None:
            return 0.0
        return max(0.0, self.level + h * self.trend)


class PredictiveAnalyticsAgent(BaseAgent):
    name = "PredictiveAnalytics"
    role = "Predicts future demand"

    BUCKET_MIN = 5
    SURGE_FACTOR = 1.6

    def setup(self):
        zones = list(self.world.city.nodes)
        self.models = {z: HoltForecaster() for z in zones}
        self.city_model = HoltForecaster(alpha=0.35, beta=0.1)
        self.long_avg = {z: None for z in zones}
        self.bucket = {z: 0 for z in zones}
        self.forecast = {}
        self.city_forecast = None
        self.errors = deque(maxlen=48)
        self.naive_errors = deque(maxlen=48)
        self.last_actual = None
        self.surges = []
        self.history = []        # (clock, actual, forecast_made_for_it)

    def step(self):
        w = self.world
        if w.demand_log:
            for zone, k in w.demand_log[-1].items():
                self.bucket[zone] += k
        if w.tick % self.BUCKET_MIN != 0:
            return

        actual = sum(self.bucket.values())
        if self.city_forecast is not None:
            self.errors.append(abs(actual - self.city_forecast))
            self.history.append((w.clock, actual, round(self.city_forecast, 2)))
        if self.last_actual is not None:
            self.naive_errors.append(abs(actual - self.last_actual))
        self.last_actual = actual

        for zone, model in self.models.items():
            y = self.bucket[zone]
            model.update(y)
            la = self.long_avg[zone]
            self.long_avg[zone] = y if la is None else 0.9 * la + 0.1 * y
        self.city_model.update(actual)

        self.forecast = {z: round(m.forecast(1), 3) for z, m in self.models.items()}
        self.city_forecast = self.city_model.forecast(1)
        self.surges = [z for z, f in self.forecast.items()
                       if f >= 1.0 and self.long_avg[z] and f > self.SURGE_FACTOR * self.long_avg[z]]
        for z in self.surges:
            self.note(f"Demand surge expected at {w.city.label(z)}: {self.forecast[z]:.2f} trips/5min")

        self.publish("demand.forecast",
                     zones={str(z): f for z, f in self.forecast.items()},
                     city_total=round(self.city_forecast, 2),
                     surge_zones=[w.city.label(z) for z in self.surges],
                     horizon_min=self.BUCKET_MIN)
        self.bucket = {z: 0 for z in self.bucket}

        mae = sum(self.errors) / len(self.errors) if self.errors else None
        naive = sum(self.naive_errors) / len(self.naive_errors) if self.naive_errors else None
        top = sorted(self.forecast.items(), key=lambda kv: -kv[1])[:3]
        self.metrics.update({
            "next_5min_city_demand": round(self.city_forecast, 2),
            "last_5min_actual": actual,
            "forecast_MAE_trips": round(mae, 2) if mae is not None else "-",
            "naive_baseline_MAE": round(naive, 2) if naive is not None else "-",
            "top_zones": ", ".join(f"{w.city.label(z)}({f:.2f})" for z, f in top),
            "surge_zones": len(self.surges),
        })


def demo():
    from core.simulation import TransportSystem
    system = TransportSystem(seed=21)
    system.run(150)
    agent = system.predictive
    agent.print_report()
    print("\n  City-wide demand: actual vs forecast (trips per 5 min)")
    print("    time   actual  forecast")
    for clock, actual, fc in agent.history[-12:]:
        print(f"    {clock}  {actual:>5}   {fc:>7.2f}")


if __name__ == "__main__":
    demo()
