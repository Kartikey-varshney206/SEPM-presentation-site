# Bus Scheduling Agent: AI Agents in Public Transport

An AI agent that optimizes bus schedules. Python program (no dependencies, Python 3.8+)
plus an interactive browser prototype.

## Run
    python bus_scheduling_agent.py        # day plan, bunching control, event, learning demo
    open bus_agent_prototype.html         # live dispatch simulation (double-click the file)

## What it does (Perceive -> Predict -> Decide -> Act -> Learn)
1. Demand forecaster: hourly profile with a learned correction from observed data.
2. Frequency optimizer: trips per hour that minimize passenger wait plus operating cost,
   within bus capacity, fleet size, and a minimum-service (equity) floor.
3. Timetable and vehicle scheduler: even departures, greedy chaining onto the fewest buses.
4. Real-time controller: holds buses at stops to prevent bunching.
5. Event handler: re-plans when a surge hits (e.g. stadium crowd).

## Tune it
Edit the CFG dict (fleet size, capacity, costs, round-trip time) and BASE_DEMAND
(hourly passengers) at the top of bus_scheduling_agent.py.

## Prototype controls
Demand slider, fleet size, speed, a toggle for the holding control (compare with and without),
and a "Stadium match ends" button.

## Notes
Data is simulated. For real use, feed GPS/AVL, ticketing and passenger-count data into the
forecaster and simulator, and read schedules from GTFS.
