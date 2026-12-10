"""Synthetic hourly passenger-count generator for a public transport network.

Produces realistic demand patterns: morning/evening commute peaks, weekend
dips, route-specific base loads, weather effects, holidays and special events.
Replace this with real ticketing / APC (automatic passenger counter) data by
providing a CSV with the same columns.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

ROUTES = {
    # route_id: (base_load, commute_sensitivity)
    "R1_Downtown_Express": (420, 1.6),
    "R2_University_Line": (310, 1.3),
    "R3_Airport_Shuttle": (180, 0.6),
    "R4_Suburb_Loop": (240, 1.4),
    "R5_Metro_Feeder": (350, 1.1),
}


def _hour_profile(hour: int, is_weekend: bool, sensitivity: float) -> float:
    """Return a demand multiplier for an hour of day."""
    if is_weekend:
        # single broad midday hump
        return 0.35 + 0.9 * np.exp(-((hour - 14) ** 2) / (2 * 4.5**2))
    morning = np.exp(-((hour - 8) ** 2) / (2 * 1.3**2))
    evening = np.exp(-((hour - 17.5) ** 2) / (2 * 1.6**2))
    midday = 0.35 * np.exp(-((hour - 13) ** 2) / (2 * 3.0**2))
    night_floor = 0.06
    return night_floor + sensitivity * (morning + 1.1 * evening) + midday


def generate_demand_data(
    start: str = "2025-01-01",
    days: int = 365,
    seed: int = 42,
) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = pd.date_range(start=start, periods=days * 24, freq="h")

    # Calendar-level random factors
    dates = pd.Series(idx.normalize().unique())
    holiday_dates = set(rng.choice(dates, size=max(1, days // 40), replace=False))
    event_dates = set(rng.choice(dates, size=max(1, days // 25), replace=False))

    # Daily weather: temperature (seasonal), rain probability
    day_of_year = idx.dayofyear.values
    seasonal_temp = 18 + 12 * np.sin(2 * np.pi * (day_of_year - 110) / 365)

    rows = []
    daily_rain = {d: rng.random() < 0.22 for d in dates}
    for route, (base, sens) in ROUTES.items():
        for i, ts in enumerate(idx):
            d = ts.normalize()
            is_weekend = ts.dayofweek >= 5
            is_holiday = d in holiday_dates
            is_event = d in event_dates
            rain = daily_rain[d]
            temp = seasonal_temp[i] + rng.normal(0, 2.0)

            mult = _hour_profile(ts.hour, is_weekend or is_holiday, sens)
            if rain:
                mult *= 1.12  # more people choose transit when raining
            if temp > 33 or temp < 2:
                mult *= 0.93  # extreme weather suppresses discretionary trips
            if is_event and 16 <= ts.hour <= 22:
                mult *= 1.35
            if route == "R3_Airport_Shuttle":
                mult = 0.6 + 0.5 * np.exp(-((ts.hour - 6) ** 2) / 18) + 0.4 * np.exp(
                    -((ts.hour - 20) ** 2) / 20
                )

            expected = base * mult
            passengers = max(0, int(rng.normal(expected, 0.08 * expected + 3)))
            rows.append(
                (ts, route, passengers, int(rain), round(float(temp), 1),
                 int(is_holiday), int(is_event))
            )

    df = pd.DataFrame(
        rows,
        columns=["timestamp", "route_id", "passengers", "rain", "temperature_c",
                 "is_holiday", "is_event"],
    )
    return df.sort_values(["route_id", "timestamp"]).reset_index(drop=True)


if __name__ == "__main__":
    out = generate_demand_data()
    out.to_csv("data/passenger_demand.csv", index=False)
    print(f"Wrote {len(out):,} rows to data/passenger_demand.csv")
