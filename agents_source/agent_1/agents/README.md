# AI Agents in Road Transportation

Ten standalone Python agents (standard library only, Python 3.8+). Each folder contains one
self-contained `agent.py` with a class and a runnable demo.

| No. | Agent | Folder | Main function |
|---|---|---|---|
| 1 | Autonomous Driving | 01_autonomous_driving | Controls self-driving vehicles |
| 2 | Traffic Management | 02_traffic_management | Controls traffic signals |
| 3 | Route Optimization | 03_route_optimization | Finds shortest and fastest routes |
| 4 | Smart Parking | 04_smart_parking | Identifies available parking spaces |
| 5 | Accident Detection | 05_accident_detection | Detects road accidents |
| 6 | Driver Monitoring | 06_driver_monitoring | Monitors driver fatigue and distraction |
| 7 | Fleet Management | 07_fleet_management | Tracks and manages vehicle fleets |
| 8 | Road Safety | 08_road_safety | Identifies dangerous road conditions |
| 9 | Vehicle Maintenance | 09_vehicle_maintenance | Predicts vehicle failures |
| 10 | Emergency Response | 10_emergency_response | Coordinates emergency vehicles |

## Run
    python 01_autonomous_driving/agent.py     # one agent
    python run_all.py                         # all demos

Sensor inputs are simulated in each demo; replace them with real data feeds (cameras, CAN bus,
GPS, loop detectors) to use the agents in practice.
