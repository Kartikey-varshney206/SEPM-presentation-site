"""Web UI (stdlib only):  python server.py  ->  http://localhost:8000"""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from route_agent import RoutePlanningAgent

agent = RoutePlanningAgent()
WEB = Path(__file__).parent / "web"


class H(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/":
            return self._send(200, (WEB / "index.html").read_bytes(), "text/html; charset=utf-8")
        if self.path == "/api/graph":
            g = agent.graph
            edges = [{"a": a, "b": b, "traffic": e.traffic, "toll": e.toll, "closed": e.closed}
                     for a in g.adj for b, e in g.adj[a].items() if a < b]
            return self._send(200, {"nodes": g.nodes, "edges": edges})
        self._send(404, {"error": "not found"})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or "{}")
        g = agent.graph
        try:
            if self.path == "/api/route":
                s, e = g.find_node(body["start"]), g.find_node(body["end"])
                via = [n for n in (g.find_node(v) for v in body.get("via", [])) if n]
                route, order = agent.plan(s, e, via, body.get("mode", "time"), body.get("avoid_tolls", False),
                                          round_trip=body.get("round_trip", False))
                if not route:
                    return self._send(200, {"error": "No route found"})
                return self._send(200, {"path": route.path, "distance_km": round(route.distance_km, 1),
                                        "minutes": round(route.minutes), "tolls": route.tolls, "order": order})
            if self.path == "/api/event":
                a, b = g.find_node(body["a"]), g.find_node(body["b"])
                if body["type"] == "close":
                    g.set_closed(a, b, True)
                elif body["type"] == "traffic":
                    g.set_traffic(a, b, body.get("factor", 3))
                else:
                    g.set_closed(a, b, False); g.set_traffic(a, b, 1)
                return self._send(200, {"ok": True})
        except (KeyError, TypeError, AttributeError):
            return self._send(400, {"error": "bad request"})
        self._send(404, {"error": "not found"})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print("Open http://localhost:8000")
    HTTPServer(("", 8000), H).serve_forever()
