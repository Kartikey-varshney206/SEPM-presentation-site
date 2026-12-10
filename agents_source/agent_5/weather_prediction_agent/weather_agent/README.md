# Weather Prediction Agent

Predicts weather-related risks along a ship's route. Python 3.8+, no extra packages.

    python agent.py --demo        # offline, synthetic storm
    python agent.py               # live forecast (internet needed)
    python agent.py --speed 12 --route route.json
    python -m unittest

## How it works
1. Observe: gets wind, gust, visibility and wave forecasts (Open-Meteo).
2. Predict: estimates arrival time at each waypoint and rates the risk then.
3. Decide: compares departure delays of 0-48 h and recommends one.

## Limits
- It applies rules to existing forecast models; it does not train its own.
- Only waypoints are checked, not the sea between them. Add more for detail.
- Forecasts cover 7 days. Later points show UNKNOWN.
- Thresholds in risk.py are examples. Not for navigation.
- Check Open-Meteo's terms before commercial use.
