"""Emergency Coordination System - Flask + SQLite backend.
Run:  pip install -r requirements.txt && python app.py   ->  http://localhost:5000
Simulation: 1 real second = 1 simulated minute. Unit positions are computed from
timestamps, so no background thread is needed."""
import math, os, sqlite3, time
from contextlib import closing
from flask import Flask, jsonify, request

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "emergency.db")
app = Flask(__name__, static_folder=os.path.join(BASE, "..", "frontend"), static_url_path="")

SPEED_KMH = 35
AREAS = {"Majestic": (12.9767, 77.5713), "Indiranagar": (12.9784, 77.6408), "Koramangala": (12.9352, 77.6245),
         "Whitefield": (12.9698, 77.7499), "Jayanagar": (12.9308, 77.5838), "Yelahanka": (13.1007, 77.5963),
         "Electronic City": (12.8452, 77.6602), "Hebbal": (13.0358, 77.5970),
         "Malleshwaram": (13.0035, 77.5643), "Banashankari": (12.9255, 77.5468)}
NEED = {"medical": ["ambulance"], "fire": ["fire", "ambulance"], "crime": ["police"],
        "accident": ["ambulance", "police"], "flood": ["police", "fire"]}
UNITS = [("A1", "ambulance", "Victoria Hospital", 12.9634, 77.5736), ("A2", "ambulance", "Whitefield Hub", 12.9698, 77.7500),
         ("A3", "ambulance", "Koramangala Hub", 12.9304, 77.6190), ("A4", "ambulance", "Hebbal Hub", 13.0358, 77.5970),
         ("F1", "fire", "Cubbon Fire Stn", 12.9716, 77.5946), ("F2", "fire", "Yelahanka Fire Stn", 13.1007, 77.5963),
         ("F3", "fire", "E-City Fire Stn", 12.8452, 77.6602), ("F4", "fire", "Jayanagar Fire Stn", 12.9308, 77.5838),
         ("P1", "police", "Cubbon Park PS", 12.9779, 77.5952), ("P2", "police", "Indiranagar PS", 12.9784, 77.6408),
         ("P3", "police", "Malleshwaram PS", 13.0035, 77.5643), ("P4", "police", "Banashankari PS", 12.9255, 77.5468)]

SCHEMA = """
CREATE TABLE IF NOT EXISTS units(id TEXT PRIMARY KEY, type TEXT, name TEXT, base_lat REAL, base_lng REAL,
  lat REAL, lng REAL, status TEXT DEFAULT 'available', inc_id INTEGER, from_lat REAL, from_lng REAL,
  to_lat REAL, to_lng REAL, eta_total INTEGER, t0 REAL);
CREATE TABLE IF NOT EXISTS incidents(id INTEGER PRIMARY KEY AUTOINCREMENT, type TEXT, area TEXT, sev INTEGER,
  description TEXT, status TEXT DEFAULT 'Pending', need TEXT, created REAL);
CREATE TABLE IF NOT EXISTS log(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, msg TEXT);
"""

def db():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row; return c

def init(reset=False):
    with closing(db()) as c:
        if reset:
            c.executescript("DROP TABLE IF EXISTS units; DROP TABLE IF EXISTS incidents; DROP TABLE IF EXISTS log;")
        c.executescript(SCHEMA)
        if not c.execute("SELECT 1 FROM units").fetchone():
            c.executemany("INSERT INTO units(id,type,name,base_lat,base_lng,lat,lng) VALUES(?,?,?,?,?,?,?)",
                          [(i, t, n, a, b, a, b) for i, t, n, a, b in UNITS])
            note(c, "System online. 12 units ready.")
        c.commit()

def note(c, msg):
    c.execute("INSERT INTO log(ts,msg) VALUES(?,?)", (time.strftime("%H:%M:%S"), msg))

def haversine(a, b):
    r = math.pi / 180
    dl, dg = (b[0] - a[0]) * r, (b[1] - a[1]) * r
    x = math.sin(dl / 2) ** 2 + math.cos(a[0] * r) * math.cos(b[0] * r) * math.sin(dg / 2) ** 2
    return 12742 * math.asin(math.sqrt(x))

def dispatch(c):
    """Highest severity first, then oldest; assign the nearest free unit of each missing type."""
    for i in c.execute("SELECT * FROM incidents WHERE status!='Resolved' ORDER BY sev DESC, created ASC").fetchall():
        missing = i["need"].split(",")
        for r in c.execute("SELECT type FROM units WHERE inc_id=?", (i["id"],)).fetchall():
            if r["type"] in missing: missing.remove(r["type"])
        dest = AREAS[i["area"]]
        for t in missing:
            free = c.execute("SELECT * FROM units WHERE type=? AND status='available'", (t,)).fetchall()
            if not free: continue
            u = min(free, key=lambda u: haversine((u["lat"], u["lng"]), dest))
            d = haversine((u["lat"], u["lng"]), dest)
            eta = max(2, round(d / SPEED_KMH * 60))
            c.execute("UPDATE units SET status='enroute',inc_id=?,from_lat=lat,from_lng=lng,to_lat=?,to_lng=?,"
                      "eta_total=?,t0=? WHERE id=?", (i["id"], dest[0], dest[1], eta, time.time(), u["id"]))
            c.execute("UPDATE incidents SET status='Dispatched' WHERE id=? AND status='Pending'", (i["id"],))
            note(c, f"{u['id']} ({u['name']}) dispatched to #{i['id']} {i['area']}: {d:.1f} km, ETA {eta} min")

def advance(c):
    now = time.time()
    for u in c.execute("SELECT * FROM units WHERE status='enroute'").fetchall():
        el = now - u["t0"]
        if el >= u["eta_total"]:
            c.execute("UPDATE units SET status='onscene',lat=to_lat,lng=to_lng WHERE id=?", (u["id"],))
            note(c, f"{u['id']} arrived at #{u['inc_id']}")
        else:
            f = el / u["eta_total"]
            c.execute("UPDATE units SET lat=?,lng=? WHERE id=?",
                      (u["from_lat"] + (u["to_lat"] - u["from_lat"]) * f, u["from_lng"] + (u["to_lng"] - u["from_lng"]) * f, u["id"]))
    for i in c.execute("SELECT * FROM incidents WHERE status='Dispatched'").fetchall():
        us = c.execute("SELECT status FROM units WHERE inc_id=?", (i["id"],)).fetchall()
        if len(us) == len(i["need"].split(",")) and all(x["status"] == "onscene" for x in us):
            c.execute("UPDATE incidents SET status='On scene' WHERE id=?", (i["id"],))
            note(c, f"#{i['id']} all units on scene")
    dispatch(c)

def create_incident(c, typ, area, sev, desc):
    cur = c.execute("INSERT INTO incidents(type,area,sev,description,need,created) VALUES(?,?,?,?,?,?)",
                    (typ, area, sev, desc[:200], ",".join(NEED[typ]), time.time()))
    note(c, f"#{cur.lastrowid} {typ.title()} reported at {area} (severity {sev})")
    return cur.lastrowid

@app.route("/")
def index():
    return app.send_static_file("index.html")

@app.get("/api/areas")
def areas():
    return jsonify({k: list(v) for k, v in AREAS.items()})

@app.get("/api/state")
def state():
    with closing(db()) as c:
        advance(c); c.commit()
        now = time.time()
        units = []
        for u in c.execute("SELECT * FROM units ORDER BY id").fetchall():
            eta = max(0, math.ceil(u["eta_total"] - (now - u["t0"]))) if u["status"] == "enroute" else 0
            units.append({"id": u["id"], "type": u["type"], "name": u["name"], "pos": [u["lat"], u["lng"]],
                          "status": u["status"], "eta": eta, "inc": u["inc_id"]})
        incs = []
        for i in c.execute("SELECT * FROM incidents ORDER BY id").fetchall():
            ass = [r["id"] for r in c.execute("SELECT id FROM units WHERE inc_id=?", (i["id"],)).fetchall()]
            incs.append({"id": i["id"], "type": i["type"], "area": i["area"], "sev": i["sev"], "desc": i["description"],
                         "status": i["status"], "need": i["need"].split(","), "assigned": ass})
        log = [[r["ts"], r["msg"]] for r in c.execute("SELECT ts,msg FROM log ORDER BY id DESC LIMIT 60").fetchall()]
        return jsonify({"units": units, "incidents": incs, "log": log})

@app.post("/api/incidents")
def add_incident():
    d = request.get_json(silent=True) or {}
    typ, area = d.get("type"), d.get("area")
    try: sev = int(d.get("severity"))
    except (TypeError, ValueError): sev = 0
    if typ not in NEED: return jsonify(error="Invalid incident type"), 400
    if area not in AREAS: return jsonify(error="Unknown location"), 400
    if not 1 <= sev <= 4: return jsonify(error="Severity must be 1-4"), 400
    with closing(db()) as c:
        iid = create_incident(c, typ, area, sev, str(d.get("description", "")))
        dispatch(c); c.commit()
    return jsonify(id=iid), 201

@app.post("/api/incidents/<int:iid>/resolve")
def resolve(iid):
    with closing(db()) as c:
        row = c.execute("SELECT status FROM incidents WHERE id=?", (iid,)).fetchone()
        if not row: return jsonify(error="Incident not found"), 404
        c.execute("UPDATE incidents SET status='Resolved' WHERE id=?", (iid,))
        c.execute("UPDATE units SET status='available',inc_id=NULL,lat=base_lat,lng=base_lng WHERE inc_id=?", (iid,))
        note(c, f"#{iid} resolved, units returned to base")
        dispatch(c); c.commit()
    return jsonify(ok=True)

@app.post("/api/demo")
def demo():
    with closing(db()) as c:
        for t, a, s, d in [("accident", "Majestic", 4, "Bus and car collision, injuries"), ("fire", "Whitefield", 3, "Apartment kitchen fire"),
                           ("crime", "Koramangala", 2, "Chain snatching reported"), ("medical", "Hebbal", 4, "Cardiac arrest")]:
            create_incident(c, t, a, s, d)
        dispatch(c); c.commit()
    return jsonify(ok=True)

@app.post("/api/reset")
def reset():
    init(reset=True)
    return jsonify(ok=True)

init()
if __name__ == "__main__":
    app.run(debug=True)
