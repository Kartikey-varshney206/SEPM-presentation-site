# Ship Fuel Optimization Agent

Python 3.8+, no extra packages.

    python main.py                 # run a simulated voyage
    python main.py --eta 200       # allow more time
    python -m unittest             # tests

## How it works
At each leg the agent observes current conditions, re-plans the remaining speeds
(dynamic programming over time), applies the first speed and logs the result.
It is a rule-and-optimization agent; it does not use machine learning or an LLM.

## Files
- vessel.py: fuel model
- optimizer.py: speed planner
- agent.py: observe / plan / act loop
- main.py: simulation and baselines
- route.csv: sample voyage (wave_angle 0 = head sea; positive current helps)

## Before real use
The ship coefficients and weather are illustrative. Calibrate against noon reports
or sensor data, connect a real weather forecast, and keep the master in charge of
speed decisions (safety, engine load limits, charter party terms).
