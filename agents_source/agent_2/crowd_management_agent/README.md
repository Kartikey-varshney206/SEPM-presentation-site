# Crowd Management System Agent (Multi-Technology Flagship)

An autonomous, full-stack **Crowd Management System Agent** for Public Transportation hubs (`Agent 2 · Subagent 6`).

## Multi-Technology Stack
- **Physics Digital Twin (`crowd_engine.py`)**: 6-zone station network (`North Entry Gates`, `Main Concourse`, `Metro Platform 1`, `Metro Platform 2`, `Bus Interchange Bay`, `South Bypass Exit`) using **Fruin Level-of-Service (A–F)** density physics and back-pressure flow dynamics.
- **Machine Learning Surge Forecaster (`scikit-learn` `HistGradientBoostingRegressor`)**: Forecasts 15-minute-ahead zone density and LoS risk.
- **Verified-Before-Recommend Controller**: Simulates every candidate intervention (`OPEN_SOUTH_BYPASS`, `THROTTLE_NORTH_GATES`, `DISPATCH_EXPRESS_SHUTTLE`, `REROUTE_PLATFORM_2`, `COMBINED_SURGE_PROTOCOL`) 8 minutes forward before applying or logging it.
- **OpenCV Computer Vision Scanner (`vision_counter.py`)**: HOG pedestrian detector + silhouette contour clustering + JET density heatmap overlay on CCTV samples, uploaded photos, or live webcam snapshots.
- **SQLite Persistent Audit Log (`crowd_state.db`)**: Tracks risk escalations, CV updates, operator overrides, and verified AI interventions.
- **Interactive HTML5 Canvas Control Room (`web/index.html`)**: Live animated passenger particles, zone density rings, 15m ML forecasts, and instant scenario triggers.

## Quick Start
```bash
python main.py --scenario train_delay --steps 8
python -m unittest discover -s tests -v
```
