"""FastAPI backend for the Transport AI Agents Showcase & Live Runner."""
from __future__ import annotations

import asyncio
import io
import os
import socket
import subprocess
import sys
import threading
import time
import zipfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict

import httpx
import websockets
from fastapi import Body, FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, Response, StreamingResponse

from agent_docs import AGENT_DOCS
from registry import AGENTS_SRC, CATEGORIES, ROOT_DIR, get_subagent, get_subagents
from runner import ARTIFACTS_DIR, load_status_cache, run_agent, run_health_check, warm_up_caches


@asynccontextmanager
async def lifespan(_app: FastAPI):
    threading.Thread(target=warm_up_caches, daemon=True).start()
    yield


app = FastAPI(title="Transport AI Agents Hub", version="1.0.0", lifespan=lifespan)

_allowed_origins = [
    o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "*").split(",") if o.strip()
] or ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root_info() -> Dict[str, str]:
    return {"service": "Transport AI Agents Hub API", "status": "ok", "health": "/health", "catalog": "/api/catalog"}


@app.get("/health")
def health_check() -> Dict[str, str]:
    return {"status": "ok"}


def _compute_stats(subagents: list[dict[str, Any]], cache: dict[str, dict[str, Any]]) -> dict[str, Any]:
    total_categories = len(CATEGORIES)
    total_subagents = len(subagents)
    uploaded = [a for a in subagents if a["status"] == "available"]
    pending = [a for a in subagents if a["status"] == "pending"]
    verified = [a for a in uploaded if cache.get(a["id"], {}).get("verified") is True]
    failed = [a for a in uploaded if cache.get(a["id"], {}).get("verified") is False]
    return {
        "total_categories": total_categories,
        "total_subagents": total_subagents,
        "uploaded_count": len(uploaded),
        "pending_count": len(pending),
        "verified_working_count": len(verified),
        "failed_count": len(failed),
    }


@app.get("/api/catalog")
def get_catalog() -> Dict[str, Any]:
    subagents = get_subagents()
    cache = load_status_cache()
    enriched = []
    for a in subagents:
        item = dict(a)
        item["runtime"] = cache.get(a["id"], {})
        item["docs"] = AGENT_DOCS.get(a["id"], {})
        if item["status"] == "available" and item.get("zip_file"):
            zp = ROOT_DIR / item["zip_file"]
            if zp.exists():
                item["zip_name"] = zp.name
                item["zip_size"] = zp.stat().st_size
                item["download_url"] = f"/api/agents/{item['id']}/download"
                if item.get("is_bundled"):
                    item["bundle_download_url"] = f"/api/agents/{item['id']}/download-bundle"
        enriched.append(item)

    cats = []
    for c in CATEGORIES:
        cat_items = [x for x in enriched if x["category_id"] == c["id"]]
        c_copy = dict(c)
        c_copy["uploaded_count"] = sum(1 for x in cat_items if x["status"] == "available")
        c_copy["pending_count"] = sum(1 for x in cat_items if x["status"] == "pending")
        c_copy["verified_count"] = sum(1 for x in cat_items if x["runtime"].get("verified") is True)
        cats.append(c_copy)

    return {
        "stats": _compute_stats(subagents, cache),
        "categories": cats,
        "subagents": enriched,
    }


@app.get("/api/stats")
def get_stats() -> Dict[str, Any]:
    return _compute_stats(get_subagents(), load_status_cache())


@app.post("/api/health-check")
def trigger_health_check() -> Dict[str, Any]:
    report = run_health_check()
    stats = _compute_stats(get_subagents(), load_status_cache())
    return {"stats": stats, "report": report}


@app.get("/api/agents/{agent_id}/files")
def get_agent_files(agent_id: str, path: str | None = None) -> Dict[str, Any]:
    agent = get_subagent(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    if agent["status"] == "pending" or not agent["source_dir"]:
        return {"files": [], "content": None}

    base_dir = (AGENTS_SRC / agent["source_dir"]).resolve()
    if not base_dir.exists():
        return {"files": [], "content": None}

    files = []
    for p in sorted(base_dir.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts and not p.name.endswith(".pyc"):
            rel = p.relative_to(base_dir).as_posix()
            # Skip large binary data/model blobs in code explorer listing preview
            files.append({
                "path": rel,
                "size": p.stat().st_size,
                "is_entry": (AGENTS_SRC / agent["entry_file"]).resolve() == p.resolve(),
            })

    selected_path = path
    if not selected_path and agent.get("entry_file"):
        entry_p = (AGENTS_SRC / agent["entry_file"]).resolve()
        if entry_p.exists():
            selected_path = entry_p.relative_to(base_dir).as_posix()
    if not selected_path and files:
        selected_path = files[0]["path"]

    content = None
    if selected_path:
        target = (base_dir / selected_path).resolve()
        if not str(target).startswith(str(base_dir)) or not target.is_file():
            raise HTTPException(status_code=400, detail="Invalid file path")
        if target.suffix.lower() in {".png", ".jpg", ".joblib", ".db", ".csv"} and target.stat().st_size > 120_000:
            content = f"[Binary or large data file: {target.name} ({target.stat().st_size:,} bytes)]"
        else:
            content = target.read_text(encoding="utf-8", errors="replace")

    return {"files": files, "selected": selected_path, "content": content}


@app.post("/api/agents/{agent_id}/run")
def execute_agent(agent_id: str, payload: Dict[str, Any] = Body(default={})) -> Dict[str, Any]:
    res = run_agent(agent_id, payload)
    stats = _compute_stats(get_subagents(), load_status_cache())
    return {**res, "stats": stats}


@app.get("/api/artifacts/{filename}")
def get_artifact(filename: str):
    target = (ARTIFACTS_DIR / filename).resolve()
    if not str(target).startswith(str(ARTIFACTS_DIR.resolve())) or not target.is_file():
        raise HTTPException(status_code=404, detail="Artifact not found")
    return FileResponse(target)


@app.get("/api/agents/{agent_id}/download")
def download_agent_zip(agent_id: str):
    agent = get_subagent(agent_id)
    if not agent or agent["status"] != "available":
        raise HTTPException(status_code=404, detail="Agent archive not available")

    zip_rel = agent.get("zip_file")
    if not agent.get("is_bundled") and zip_rel:
        zp = (ROOT_DIR / zip_rel).resolve()
        if zp.is_file():
            return FileResponse(zp, media_type="application/zip", filename=zp.name)

    # For bundled archives (Agents 1, 3, 6, 8), build a clean single-subagent ZIP on the fly
    entry = (AGENTS_SRC / agent["entry_file"]).resolve()
    src_dir = (AGENTS_SRC / agent["source_dir"]).resolve()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        if agent["category_id"] == "cat-1":
            # Agent 1 has its own subfolder (e.g. 01_autonomous_driving/agent.py)
            for f in sorted(src_dir.rglob("*")):
                if f.is_file() and "__pycache__" not in f.parts and not f.name.endswith(".pyc"):
                    zf.write(f, arcname=f"{src_dir.name}/{f.relative_to(src_dir).as_posix()}")
            dl_name = f"{src_dir.name}.zip"
        elif agent["category_id"] == "cat-7":
            # Agent 7 subagents depend on core/ and run_agent.py inside MultiAgent_Smart_Transport
            if entry.is_file():
                zf.write(entry, arcname=f"agents/{entry.name}")
            core_dir = src_dir / "core"
            for f in sorted(core_dir.rglob("*.py")):
                zf.write(f, arcname=f"core/{f.relative_to(core_dir).as_posix()}")
            for extra in ("run_agent.py", "README.md", "requirements.txt"):
                ep = src_dir / extra
                if ep.is_file():
                    zf.write(ep, arcname=extra)
            dl_name = f"{entry.stem}.zip"
        else:
            if entry.is_file():
                zf.write(entry, arcname=entry.name)
            req = src_dir / "requirements.txt"
            if req.is_file():
                zf.write(req, arcname="requirements.txt")
            dl_name = f"{entry.stem}.zip"
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{dl_name}"'},
    )


@app.get("/api/agents/{agent_id}/download-bundle")
def download_agent_bundle(agent_id: str):
    agent = get_subagent(agent_id)
    if not agent or agent["status"] != "available" or not agent.get("zip_file"):
        raise HTTPException(status_code=404, detail="Bundle archive not available")
    zp = (ROOT_DIR / agent["zip_file"]).resolve()
    if not zp.is_file():
        raise HTTPException(status_code=404, detail="Bundle ZIP not found")
    return FileResponse(zp, media_type="application/zip", filename=zp.name)


# ---------------------------------------------------------------------------
# Embedded Interactive Sub-Apps (Bus Prototype, Route Planning, Emergency)
# ---------------------------------------------------------------------------

THEME_OVERRIDE = """<style>
body { background: #fffbf7 !important; color: #1c1917 !important; font-family: 'Inter', system-ui, sans-serif !important; }
header, .topbar { background: linear-gradient(135deg, #f97316, #ea580c) !important; color: #ffffff !important; border-bottom: none !important; }
button:not(.alt):not(.danger) { background: #ea580c !important; color: #ffffff !important; border-color: #ea580c !important; }
.panel, .card { border-color: #f0e2d4 !important; }
</style></head>"""


_karnataka_app_instance = None


def _get_karnataka_app():
    global _karnataka_app_instance
    if _karnataka_app_instance is None:
        kt_dir = str(AGENTS_SRC / "agent_2" / "public_transport_route_agent" / "karnataka-transit-agent")
        if kt_dir not in sys.path:
            sys.path.insert(0, kt_dir)
        from app.main import app as kt_app
        _karnataka_app_instance = kt_app
    return _karnataka_app_instance


@app.get("/apps/public-transport-route/")
def serve_karnataka_transit_ui():
    html_path = (
        AGENTS_SRC
        / "agent_2"
        / "public_transport_route_agent"
        / "karnataka-transit-agent"
        / "app"
        / "static"
        / "index.html"
    )
    if not html_path.exists():
        raise HTTPException(status_code=404, detail="Karnataka transit UI not found")
    html = (
        html_path.read_text(encoding="utf-8")
        .replace("'/api/", "'/apps/public-transport-route/api/")
        .replace("`/api/", "`/apps/public-transport-route/api/")
        .replace('"/static/', '"/apps/public-transport-route/static/')
        .replace("(/static/", "(/apps/public-transport-route/static/")
    )
    return HTMLResponse(html)


@app.get("/apps/public-transport-route/static/{subpath:path}")
def serve_karnataka_static(subpath: str):
    static_root = (
        AGENTS_SRC
        / "agent_2"
        / "public_transport_route_agent"
        / "karnataka-transit-agent"
        / "app"
        / "static"
    ).resolve()
    target = (static_root / subpath).resolve()
    if not str(target).startswith(str(static_root)) or not target.is_file():
        raise HTTPException(status_code=404, detail="Static file not found")
    return FileResponse(target)


@app.api_route("/apps/public-transport-route/api/{subpath:path}", methods=["GET", "POST"])
async def proxy_karnataka_api(subpath: str, request: Request):
    import httpx
    kt_app = _get_karnataka_app()
    body = await request.body()
    query_str = f"?{request.url.query}" if request.url.query else ""
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=kt_app), base_url="http://kt") as client:
        resp = await client.request(
            method=request.method,
            url=f"/api/{subpath}{query_str}",
            content=body if body else None,
            headers={"content-type": request.headers.get("content-type", "application/json")},
        )
    return Response(content=resp.content, status_code=resp.status_code, media_type=resp.headers.get("content-type", "application/json"))


_crowd_agent_instance = None


def _get_crowd_agent():
    global _crowd_agent_instance
    if _crowd_agent_instance is None:
        cm_dir = str(AGENTS_SRC / "agent_2" / "crowd_management_agent")
        if cm_dir not in sys.path:
            sys.path.insert(0, cm_dir)
        from crowd_engine import CrowdManagementAgent
        _crowd_agent_instance = CrowdManagementAgent()
    return _crowd_agent_instance


@app.get("/apps/crowd-management/")
def serve_crowd_management_ui():
    html_path = AGENTS_SRC / "agent_2" / "crowd_management_agent" / "web" / "index.html"
    if not html_path.exists():
        raise HTTPException(status_code=404, detail="Crowd management UI not found")
    html = html_path.read_text(encoding="utf-8").replace('const API = "/api";', 'const API = "/apps/crowd-management/api";')
    return HTMLResponse(html)


@app.get("/apps/crowd-management/api/state")
def crowd_state():
    return _get_crowd_agent().snapshot()


@app.post("/apps/crowd-management/api/step")
async def crowd_step(request: Request):
    body = await request.json() if (await request.body()) else {}
    return _get_crowd_agent().step(dt_min=float(body.get("dt_min", 1.0)))


@app.post("/apps/crowd-management/api/scenario")
async def crowd_scenario(request: Request):
    body = await request.json()
    return _get_crowd_agent().apply_scenario(str(body.get("scenario", "normal_peak")))


@app.post("/apps/crowd-management/api/control")
async def crowd_control(request: Request):
    body = await request.json()
    return _get_crowd_agent().toggle_control(body)


@app.post("/apps/crowd-management/api/vision")
async def crowd_vision(request: Request):
    import base64
    cm_dir = str(AGENTS_SRC / "agent_2" / "crowd_management_agent")
    if cm_dir not in sys.path:
        sys.path.insert(0, cm_dir)
    from crowd_engine import ZONES
    from vision_counter import analyze_crowd_image, ensure_sample_frames

    body = await request.json()
    zone_id = str(body.get("zone_id", "metro_p1"))
    area = ZONES.get(zone_id, ZONES["metro_p1"]).area_sqm

    if body.get("image_data_url"):
        raw = str(body["image_data_url"])
        b64_part = raw.split(",", 1)[1] if "," in raw else raw
        img_bytes = base64.b64decode(b64_part)
        res = analyze_crowd_image(img_bytes, zone_area_sqm=area, is_synthetic_sample=False)
    else:
        samples = ensure_sample_frames()
        s_key = str(body.get("sample", "rush"))
        if s_key not in samples:
            s_key = "rush"
        img_bytes = samples[s_key].read_bytes()
        res = analyze_crowd_image(img_bytes, zone_area_sqm=area, is_synthetic_sample=True)

    if body.get("inject", True) and not res.get("flagged"):
        res["state"] = _get_crowd_agent().inject_vision_count(zone_id, res["estimated_zone_passengers"])
    elif res.get("flagged"):
        ag = _get_crowd_agent()
        ag._log("VISION_FLAGGED", res["crowd_detail"], zone_id)
        res["state"] = ag.snapshot()
    return res


_coord_agent_instance = None


def _get_coord_agent():
    global _coord_agent_instance
    if _coord_agent_instance is None:
        tc_dir = str(AGENTS_SRC / "agent_2" / "transport_coordination_agent")
        if tc_dir not in sys.path:
            sys.path.insert(0, tc_dir)
        from coord_engine import TransportCoordinationAgent
        _coord_agent_instance = TransportCoordinationAgent()
    return _coord_agent_instance


@app.get("/apps/transport-coordination/")
def serve_transport_coord_ui():
    html_path = AGENTS_SRC / "agent_2" / "transport_coordination_agent" / "web" / "index.html"
    if not html_path.exists():
        raise HTTPException(status_code=404, detail="Transport coordination UI not found")
    html = html_path.read_text(encoding="utf-8").replace('const API = "/api";', 'const API = "/apps/transport-coordination/api";')
    return HTMLResponse(html)


@app.get("/apps/transport-coordination/api/state")
def coord_state():
    return _get_coord_agent().snapshot()


@app.post("/apps/transport-coordination/api/scenario")
async def coord_scenario(request: Request):
    body = await request.json()
    return _get_coord_agent().apply_scenario(str(body.get("scenario", "morning_pulse")))


@app.post("/apps/transport-coordination/api/optimize")
async def coord_optimize():
    ag = _get_coord_agent()
    opt = ag.optimize_step()
    snap = ag.snapshot()
    snap["last_optimization"] = opt
    return snap


@app.post("/apps/transport-coordination/api/control")
async def coord_control(request: Request):
    body = await request.json()
    return _get_coord_agent().toggle_control(body)


@app.post("/apps/transport-coordination/api/delay")
async def coord_delay(request: Request):
    body = await request.json()
    return _get_coord_agent().inject_delay(str(body.get("transfer_id", "TX-101")), float(body.get("delay_min", 4.5)))


@app.post("/apps/transport-coordination/api/step")
async def coord_step():
    return _get_coord_agent().step(dt_min=1.0)


_multiagent_runner = None


def _get_multiagent_runner():
    global _multiagent_runner
    if _multiagent_runner is None:
        ma_dir = str(AGENTS_SRC / "agent_7" / "multiagent_smart_transport" / "MultiAgent_Smart_Transport")
        if ma_dir not in sys.path:
            sys.path.insert(0, ma_dir)
        from dashboard.server import SimulationRunner
        _multiagent_runner = SimulationRunner(seed=42, vehicles=16)
    return _multiagent_runner


@app.get("/apps/multiagent-transport/")
def serve_multiagent_transport_ui():
    html_path = (
        AGENTS_SRC
        / "agent_7"
        / "multiagent_smart_transport"
        / "MultiAgent_Smart_Transport"
        / "dashboard"
        / "index.html"
    )
    if not html_path.exists():
        raise HTTPException(status_code=404, detail="Multi-Agent Transport dashboard not found")
    html = (
        html_path.read_text(encoding="utf-8")
        .replace("'/api/state'", "'/apps/multiagent-transport/api/state'")
        .replace("`/api/control", "`/apps/multiagent-transport/api/control")
    )
    return HTMLResponse(html)


@app.get("/apps/multiagent-transport/api/state")
def multiagent_state():
    return _get_multiagent_runner().state()


@app.get("/apps/multiagent-transport/api/control")
def multiagent_control(action: str = "", value: str | None = None):
    _get_multiagent_runner().control(action, value)
    return {"ok": True}


_streamlit_procs: Dict[int, subprocess.Popen] = {}
_streamlit_lock = threading.Lock()


def _ensure_streamlit(app_dir: Path, port: int, base_path: str) -> None:
    def _port_open() -> bool:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.4):
                return True
        except OSError:
            return False

    if _port_open():
        return

    with _streamlit_lock:
        if _port_open():
            return
        proc = _streamlit_procs.get(port)
        if proc is None or proc.poll() is not None:
            _streamlit_procs[port] = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "streamlit",
                    "run",
                    "app.py",
                    "--server.port",
                    str(port),
                    "--server.address",
                    "127.0.0.1",
                    "--server.baseUrlPath",
                    base_path,
                    "--server.headless",
                    "true",
                    "--server.enableCORS",
                    "false",
                    "--server.enableXsrfProtection",
                    "false",
                    "--browser.gatherUsageStats",
                    "false",
                ],
                cwd=str(app_dir),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
    for _ in range(40):
        if _port_open():
            return
        time.sleep(0.35)


async def _proxy_streamlit_http(app_dir: Path, port: int, base_path: str, subpath: str, request: Request) -> Response:
    _ensure_streamlit(app_dir, port, base_path)
    target = f"http://127.0.0.1:{port}{base_path}/{subpath.lstrip('/')}"
    if request.url.query:
        target += f"?{request.url.query}"
    headers = {k: v for k, v in request.headers.items() if k.lower() not in ("host", "content-length", "connection")}
    body = await request.body()
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.request(request.method, target, content=body or None, headers=headers)
    excluded = {"content-encoding", "transfer-encoding", "connection", "content-length", "x-frame-options"}
    resp_headers = {k: v for k, v in resp.headers.items() if k.lower() not in excluded}
    return Response(content=resp.content, status_code=resp.status_code, headers=resp_headers, media_type=resp.headers.get("content-type"))


async def _proxy_streamlit_ws(app_dir: Path, port: int, base_path: str, subpath: str, ws: WebSocket) -> None:
    _ensure_streamlit(app_dir, port, base_path)
    proto_hdr = ws.headers.get("sec-websocket-protocol")
    subprotocols = [p.strip() for p in proto_hdr.split(",") if p.strip()] if proto_hdr else None
    await ws.accept(subprotocol=subprotocols[0] if subprotocols else None)
    qs = f"?{ws.url.query}" if ws.url.query else ""
    upstream_url = f"ws://127.0.0.1:{port}{base_path}/{subpath.lstrip('/')}{qs}"
    try:
        async with websockets.connect(upstream_url, subprotocols=subprotocols, max_size=None) as upstream:
            async def _c2u() -> None:
                while True:
                    msg = await ws.receive()
                    if msg.get("type") == "websocket.disconnect":
                        break
                    if msg.get("text") is not None:
                        await upstream.send(msg["text"])
                    elif msg.get("bytes") is not None:
                        await upstream.send(msg["bytes"])

            async def _u2c() -> None:
                async for msg in upstream:
                    if isinstance(msg, bytes):
                        await ws.send_bytes(msg)
                    else:
                        await ws.send_text(msg)

            done, pending = await asyncio.wait(
                [asyncio.create_task(_c2u()), asyncio.create_task(_u2c())],
                return_when=asyncio.FIRST_COMPLETED,
            )
            for task in pending:
                task.cancel()
    except (WebSocketDisconnect, Exception):
        pass


_STREAMLIT_ROUTES = {
    "air-traffic": (AGENTS_SRC / "agent_4" / "air_traffic_management", 8501, "/apps/air-traffic"),
    "airport-security": (AGENTS_SRC / "agent_4" / "airport_security_agent", 8502, "/apps/airport-security"),
}


@app.api_route("/apps/air-traffic/{subpath:path}", methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "HEAD"])
async def proxy_air_traffic_http(subpath: str, request: Request):
    return await _proxy_streamlit_http(*_STREAMLIT_ROUTES["air-traffic"], subpath, request)


@app.websocket("/apps/air-traffic/{subpath:path}")
async def proxy_air_traffic_ws(subpath: str, websocket: WebSocket):
    await _proxy_streamlit_ws(*_STREAMLIT_ROUTES["air-traffic"], subpath, websocket)


@app.api_route("/apps/airport-security/{subpath:path}", methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "HEAD"])
async def proxy_airport_security_http(subpath: str, request: Request):
    return await _proxy_streamlit_http(*_STREAMLIT_ROUTES["airport-security"], subpath, request)


@app.websocket("/apps/airport-security/{subpath:path}")
async def proxy_airport_security_ws(subpath: str, websocket: WebSocket):
    await _proxy_streamlit_ws(*_STREAMLIT_ROUTES["airport-security"], subpath, websocket)


@app.get("/apps/bus-prototype/")
def serve_bus_prototype():
    html_path = AGENTS_SRC / "agent_2" / "bus_scheduling_agent" / "bus-scheduling-agent" / "bus_agent_prototype.html"
    if not html_path.exists():
        raise HTTPException(status_code=404, detail="Bus prototype not found")
    return HTMLResponse(html_path.read_text(encoding="utf-8"))


_route_agent_instance = None


def _get_route_agent():
    global _route_agent_instance
    if _route_agent_instance is None:
        rp_dir = str(AGENTS_SRC / "agent_7" / "route_planning_agent" / "route_planning_agent")
        if rp_dir not in sys.path:
            sys.path.insert(0, rp_dir)
        from route_agent import RoutePlanningAgent
        _route_agent_instance = RoutePlanningAgent()
    return _route_agent_instance


@app.get("/apps/route-planning/")
def serve_route_planning_ui():
    html_path = AGENTS_SRC / "agent_7" / "route_planning_agent" / "route_planning_agent" / "web" / "index.html"
    if not html_path.exists():
        raise HTTPException(status_code=404, detail="Route planning UI not found")
    html = (
        html_path.read_text(encoding="utf-8")
        .replace("fetch('/api/", "fetch('/apps/route-planning/api/")
    )
    return HTMLResponse(html)


@app.get("/apps/route-planning/api/graph")
def route_planning_graph():
    ag = _get_route_agent()
    g = ag.graph
    edges = [
        {"a": a, "b": b, "traffic": e.traffic, "toll": e.toll, "closed": e.closed}
        for a in g.adj
        for b, e in g.adj[a].items()
        if a < b
    ]
    return {"nodes": g.nodes, "edges": edges}


@app.post("/apps/route-planning/api/route")
async def route_planning_route(request: Request):
    body = await request.json()
    ag = _get_route_agent()
    g = ag.graph
    s, e = g.find_node(body["start"]), g.find_node(body["end"])
    via = [n for n in (g.find_node(v) for v in body.get("via", [])) if n]
    route, order = ag.plan(
        s,
        e,
        via,
        body.get("mode", "time"),
        body.get("avoid_tolls", False),
        round_trip=body.get("round_trip", False),
    )
    if not route:
        return {"error": "No route found"}
    return {
        "path": route.path,
        "distance_km": round(route.distance_km, 1),
        "minutes": round(route.minutes),
        "tolls": route.tolls,
        "order": order,
    }


@app.post("/apps/route-planning/api/event")
async def route_planning_event(request: Request):
    body = await request.json()
    ag = _get_route_agent()
    g = ag.graph
    a, b = g.find_node(body["a"]), g.find_node(body["b"])
    if body["type"] == "close":
        g.set_closed(a, b, True)
    elif body["type"] == "traffic":
        g.set_traffic(a, b, body.get("factor", 3))
    else:
        g.set_closed(a, b, False)
        g.set_traffic(a, b, 1)
    return {"ok": True}


_emergency_flask_app = None


def _get_emergency_flask():
    global _emergency_flask_app
    if _emergency_flask_app is None:
        em_backend = str(AGENTS_SRC / "agent_7" / "emergency_system" / "emergency-system" / "backend")
        if em_backend not in sys.path:
            sys.path.insert(0, em_backend)
        import app as em_app
        _emergency_flask_app = em_app.app
    return _emergency_flask_app


@app.get("/apps/emergency-system/")
def serve_emergency_ui():
    html_path = AGENTS_SRC / "agent_7" / "emergency_system" / "emergency-system" / "frontend" / "index.html"
    if not html_path.exists():
        raise HTTPException(status_code=404, detail="Emergency system UI not found")
    html = (
        html_path.read_text(encoding="utf-8")
        .replace('const API="/api";', 'const API="/apps/emergency-system/api";')
    )
    return HTMLResponse(html)


@app.api_route("/apps/emergency-system/api/{subpath:path}", methods=["GET", "POST"])
async def proxy_emergency_api(subpath: str, request: Request):
    flask_app = _get_emergency_flask()
    client = flask_app.test_client()
    body = await request.body()
    resp = client.open(
        path=f"/api/{subpath}",
        method=request.method,
        data=body if body else None,
        content_type=request.headers.get("content-type", "application/json"),
        query_string=request.url.query,
    )
    return Response(content=resp.data, status_code=resp.status_code, media_type=resp.mimetype)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
        reload=False,
    )
