"""
Live web dashboard (Python standard library only - no Flask needed).

    python main.py --dashboard            then open http://localhost:8000

The simulation runs in a background thread; the browser polls /api/state.
Controls: pause / resume / speed / reset / inject accident.
"""
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from core.simulation import TransportSystem

HERE = os.path.dirname(os.path.abspath(__file__))


class SimulationRunner:
    def __init__(self, seed=42, vehicles=16):
        self.seed, self.vehicles = seed, vehicles
        self.lock = threading.Lock()
        self.paused = False
        self.speed = 2.0                 # simulated minutes per real second
        self.system = TransportSystem(seed=seed, n_vehicles=vehicles)
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while True:
            if not self.paused:
                with self.lock:
                    self.system.step()
            time.sleep(1.0 / max(0.1, self.speed))

    def state(self):
        with self.lock:
            data = self.system.snapshot()
        data["paused"], data["speed"] = self.paused, self.speed
        return data

    def control(self, action, value=None):
        with self.lock:
            if action == "pause":
                self.paused = True
            elif action == "resume":
                self.paused = False
            elif action == "speed" and value:
                self.speed = max(0.5, min(20.0, float(value)))
            elif action == "reset":
                self.seed += 1
                self.system = TransportSystem(seed=self.seed, n_vehicles=self.vehicles)
            elif action == "accident":
                w = self.system.world
                free = [k for k in w.city.undirected_roads() if not w.city.roads[k].incident]
                if free:
                    w.create_incident(w.rng.choice(free))
            elif action == "rain":
                self.system.world.weather = "RAIN" if self.system.world.weather != "RAIN" else "CLEAR"


def make_handler(runner):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, code, body, ctype):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            url = urlparse(self.path)
            if url.path in ("/", "/index.html"):
                with open(os.path.join(HERE, "index.html"), "rb") as f:
                    self._send(200, f.read(), "text/html; charset=utf-8")
            elif url.path == "/api/state":
                self._send(200, json.dumps(runner.state(), default=str).encode(), "application/json")
            elif url.path == "/api/control":
                q = parse_qs(url.query)
                runner.control(q.get("action", [""])[0], q.get("value", [None])[0])
                self._send(200, b'{"ok": true}', "application/json")
            else:
                self._send(404, b"not found", "text/plain")

    return Handler


def serve(port=8000, seed=42, vehicles=16):
    runner = SimulationRunner(seed=seed, vehicles=vehicles)
    server = ThreadingHTTPServer(("0.0.0.0", port), make_handler(runner))
    print(f"Dashboard running at  http://localhost:{port}   (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
