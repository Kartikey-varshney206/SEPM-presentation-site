# Passenger Demand Prediction Agent

**AI Agents in Public Transportation: Passenger Demand Prediction Agent** predicts passenger demand
per route and hour, then turns forecasts into operational recommendations (extra buses, headway
changes, crowding alerts).

## How the agent works

| Stage | What it does | Code |
|-------|--------------|------|
| Perceive | Reads recent hourly passenger counts plus context (rain, temperature, holiday, event) | `src/features.py` |
| Predict | Gradient-boosted model forecasts the next N hours per route (recursive multi-step) | `src/agent.py` → `forecast()` |
| Act | Converts demand into buses needed, suggested headway, and a status (LOW / NORMAL / HIGH / CRITICAL) | `src/agent.py` → `recommend()` |

## Quick start

```bash
pip install -r requirements.txt
python train.py            # generates synthetic data, trains, saves model + metrics + plot
python predict.py          # forecasts next 24h and prints recommendations
python -m pytest tests -q  # optional: run tests
```

Outputs are written to `models/`, `outputs/` (`metrics.json`, `actual_vs_predicted.png`,
`recommendations.csv`) and `data/passenger_demand.csv`.

## Use your own data

Provide a CSV with hourly rows per route:

`timestamp, route_id, passengers, rain, temperature_c, is_holiday, is_event`

```bash
python train.py --csv my_data.csv
python predict.py --history my_data.csv --horizon 24
```

## Project layout

```
passenger_demand_agent/
├── README.md
├── requirements.txt
├── train.py            # train + evaluate + save
├── predict.py          # run the agent / get recommendations
├── src/
│   ├── data_generator.py   # synthetic data with commute peaks, weather, events
│   ├── features.py         # calendar, lag and rolling features
│   └── agent.py            # PassengerDemandAgent (train / forecast / recommend)
└── tests/test_agent.py
```

## Tuning

Edit constants at the top of `src/agent.py`: `BUS_CAPACITY`, `BASE_HEADWAY_MIN`,
`CROWDING_THRESHOLD`.
