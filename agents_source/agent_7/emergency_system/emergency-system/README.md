# Emergency Coordination System (Flask + SQLite + JS)

## Run
    cd backend
    pip install -r requirements.txt
    python app.py
Open http://localhost:5000 and click "Run demo".

## Structure
    backend/app.py          REST API, dispatch engine, SQLite storage
    frontend/index.html     Dashboard (map, incidents, units, log) polling the API every second

## API
| Method | Endpoint                       | Purpose                                   |
|--------|--------------------------------|-------------------------------------------|
| GET    | /api/areas                     | Locations and coordinates                 |
| GET    | /api/state                     | Units, incidents, log (advances simulation)|
| POST   | /api/incidents                 | {type, area, severity, description}       |
| POST   | /api/incidents/<id>/resolve    | Resolve and free units                    |
| POST   | /api/demo                      | Create 4 sample incidents                 |
| POST   | /api/reset                     | Reset database                            |

## Logic
Incidents are sorted by severity then age. For each unit type an incident needs (medical: ambulance;
fire: fire + ambulance; crime: police; accident: ambulance + police; flood: police + fire), the nearest
free unit (haversine distance) is dispatched. ETA = distance / 35 km/h. 1 real second = 1 simulated minute.
