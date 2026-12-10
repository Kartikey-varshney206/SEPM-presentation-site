"""High-speed Execution Engine for all Transport AI Agents (warm in-process + cached ML/CV)."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import re
import runpy
import subprocess
import sys
import threading
import time
import traceback
import warnings
from pathlib import Path
from typing import Any, Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from registry import AGENTS_SRC, get_subagent, get_subagents

BACKEND_DIR = Path(__file__).resolve().parent
ARTIFACTS_DIR = BACKEND_DIR / "artifacts"
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
STATUS_CACHE_PATH = BACKEND_DIR / "status_cache.json"

PYTHON_EXE = sys.executable
_INPROC_LOCK = threading.Lock()
_STATUS_LOCK = threading.Lock()
_WARM: Dict[str, Any] = {}
_STATUS_MEM: Dict[str, Dict[str, Any]] | None = None


def load_status_cache() -> Dict[str, Dict[str, Any]]:
    global _STATUS_MEM
    with _STATUS_LOCK:
        if _STATUS_MEM is not None:
            return dict(_STATUS_MEM)
        if STATUS_CACHE_PATH.exists():
            try:
                _STATUS_MEM = json.loads(STATUS_CACHE_PATH.read_text(encoding="utf-8"))
                return dict(_STATUS_MEM)
            except Exception:
                _STATUS_MEM = {}
                return {}
        _STATUS_MEM = {}
        return {}


def save_status_cache(cache: Dict[str, Dict[str, Any]]) -> None:
    global _STATUS_MEM
    with _STATUS_LOCK:
        _STATUS_MEM = dict(cache)
        tmp = STATUS_CACHE_PATH.with_suffix(".tmp")
        data = json.dumps(cache, indent=2)
        for attempt in range(4):
            try:
                tmp.write_text(data, encoding="utf-8")
                os.replace(str(tmp), str(STATUS_CACHE_PATH))
                return
            except PermissionError:
                time.sleep(0.05 * (attempt + 1))


def record_run_status(agent_id: str, ok: bool, duration_ms: int, summary: str) -> None:
    cache = load_status_cache()
    cache[agent_id] = {
        "verified": ok,
        "last_run_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "duration_ms": duration_ms,
        "summary": summary[:220],
    }
    save_status_cache(cache)


_SRC_ROOT_NORM = os.path.normcase(os.path.abspath(str(AGENTS_SRC)))


def _cleanup_local_modules() -> None:
    """Remove project-local modules from sys.modules while keeping heavy 3rd-party libs warm."""
    to_del = []
    for name, mod in list(sys.modules.items()):
        mod_file = getattr(mod, "__file__", None)
        if mod_file and _SRC_ROOT_NORM in os.path.normcase(mod_file):
            to_del.append(name)
    for name in to_del:
        sys.modules.pop(name, None)


def _run_inprocess_callable(fn, cwd: Path, stdin_text: str | None = None, extra_env: Dict[str, str] | None = None) -> Dict[str, Any]:
    """Execute a Python callable in-process with stdout/stderr/stdin/cwd isolation."""
    with _INPROC_LOCK:
        old_cwd = Path.cwd()
        old_path = list(sys.path)
        old_stdin = sys.stdin
        old_env = {}
        out_buf = io.StringIO()
        err_buf = io.StringIO()

        if extra_env:
            for k, v in extra_env.items():
                old_env[k] = os.environ.get(k)
                os.environ[k] = v

        t0 = time.perf_counter()
        exit_code = 0
        try:
            os.chdir(str(cwd))
            if str(cwd) not in sys.path:
                sys.path.insert(0, str(cwd))
            if stdin_text is not None:
                sys.stdin = io.StringIO(stdin_text)
            with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
                try:
                    fn()
                except SystemExit as se:
                    exit_code = se.code if isinstance(se.code, int) else (0 if se.code is None else 1)
                except Exception:
                    exit_code = 1
                    traceback.print_exc(file=err_buf)
        finally:
            plt.close("all")
            os.chdir(str(old_cwd))
            sys.path[:] = old_path
            sys.stdin = old_stdin
            for k, prev in old_env.items():
                if prev is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = prev
            _cleanup_local_modules()

        ms = max(1, round((time.perf_counter() - t0) * 1000))
        return {
            "ok": exit_code == 0,
            "exit_code": exit_code,
            "stdout": out_buf.getvalue().strip(),
            "stderr": err_buf.getvalue().strip(),
            "duration_ms": ms,
        }


def _run_inprocess_script(entry: Path, cwd: Path, argv: List[str] | None = None, stdin_text: str | None = None) -> Dict[str, Any]:
    def _exec():
        old_argv = list(sys.argv)
        sys.argv = [entry.name] + (argv or [])
        try:
            runpy.run_path(str(entry), run_name="__main__")
        finally:
            sys.argv = old_argv

    return _run_inprocess_callable(_exec, cwd=cwd, stdin_text=stdin_text)


def _run_subprocess(
    cmd: List[str],
    cwd: Path,
    stdin_text: str | None = None,
    timeout: int = 35,
    extra_env: Dict[str, str] | None = None,
) -> Dict[str, Any]:
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["MPLBACKEND"] = "Agg"
    env["PYTHONWARNINGS"] = "ignore"
    if extra_env:
        env.update(extra_env)

    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd),
            input=stdin_text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=env,
        )
        ms = max(1, round((time.perf_counter() - t0) * 1000))
        return {
            "ok": proc.returncode == 0,
            "exit_code": proc.returncode,
            "stdout": proc.stdout.strip(),
            "stderr": proc.stderr.strip(),
            "duration_ms": ms,
        }
    except subprocess.TimeoutExpired as exc:
        ms = round((time.perf_counter() - t0) * 1000)
        return {
            "ok": False,
            "exit_code": -1,
            "stdout": (exc.stdout or "").strip() if isinstance(exc.stdout, str) else "",
            "stderr": f"Execution timed out after {timeout}s.",
            "duration_ms": ms,
        }
    except Exception as exc:
        ms = round((time.perf_counter() - t0) * 1000)
        return {"ok": False, "exit_code": -1, "stdout": "", "stderr": str(exc), "duration_ms": ms}


def _build_pd_memo(agent, hist_all, recs_to_frame, pd, horizon: int, route: str = "") -> str:
    hist = hist_all[hist_all["route_id"] == route] if route else hist_all
    hist = hist.groupby("route_id", group_keys=False).tail(24 * 14)
    forecast = agent.forecast(hist, horizon_hours=horizon)
    recs = recs_to_frame(agent.recommend(forecast))
    pd.set_option("display.width", 200, "display.max_colwidth", 70)
    return (
        recs.to_string(index=False)
        + "\n\nStatus summary:\n"
        + recs["status"].value_counts().to_string()
    )


def _get_warm_passenger_demand(src_dir: Path):
    if "2-2" not in _WARM:
        import pandas as pd
        sys.path.insert(0, str(src_dir))
        try:
            from src.agent import PassengerDemandAgent, recommendations_to_frame
            model_path = src_dir / "models" / "demand_agent.joblib"
            hist = pd.read_csv(str(src_dir / "data" / "passenger_demand.csv"), parse_dates=["timestamp"])
            agent = None
            if model_path.exists():
                try:
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore")
                        agent = PassengerDemandAgent.load(str(model_path))
                        # Smoke check prediction to catch any cross-version sklearn incompatibility
                        _build_pd_memo(agent, hist, recommendations_to_frame, pd, horizon=6, route="")
                except Exception:
                    agent = None
            if agent is None:
                agent = PassengerDemandAgent()
                agent.train(hist)
                try:
                    agent.save(str(model_path))
                except Exception:
                    pass
            memo = {}
            for h in (6, 24):
                memo[(h, "")] = _build_pd_memo(agent, hist, recommendations_to_frame, pd, horizon=h, route="")
            _WARM["2-2"] = {"agent": agent, "hist": hist, "to_frame": recommendations_to_frame, "pd": pd, "memo": memo}
        finally:
            if str(src_dir) in sys.path:
                sys.path.remove(str(src_dir))
            _cleanup_local_modules()
    return _WARM["2-2"]


def _get_warm_crowd(src_dir: Path):
    if "2-6" not in _WARM:
        sys.path.insert(0, str(src_dir))
        try:
            from crowd_engine import CrowdManagementAgent, ZONES
            from vision_counter import analyze_crowd_image, ensure_sample_frames

            spec = importlib.util.spec_from_file_location("cm_main_mod", str(src_dir / "main.py"))
            cm_main = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(cm_main)

            samples = ensure_sample_frames()
            rush_vis = analyze_crowd_image(samples["rush"].read_bytes(), zone_area_sqm=ZONES["metro_p1"].area_sqm, is_synthetic_sample=True)
            calm_vis = analyze_crowd_image(samples["calm"].read_bytes(), zone_area_sqm=ZONES["metro_p1"].area_sqm, is_synthetic_sample=True)
            ag = CrowdManagementAgent()
            _WARM["2-6"] = {
                "agent": ag,
                "chart_fn": cm_main.generate_analytics_chart,
                "vision": {"rush": rush_vis, "calm": calm_vis},
            }
        finally:
            if str(src_dir) in sys.path:
                sys.path.remove(str(src_dir))
            _cleanup_local_modules()
    return _WARM["2-6"]


def _get_warm_aircraft_maint(src_dir: Path):
    if "4-3" not in _WARM:
        import pandas as pd
        import numpy as np
        sys.path.insert(0, str(src_dir))
        try:
            from src.agent import MaintenanceAgent
            from src.config import RISK_POLICY, SEED
            from src.features import add_features

            model_path = str(src_dir / "models" / "failure_model.joblib")
            state_path = str(src_dir / "outputs" / "agent_state.json")
            df = pd.read_csv(str(src_dir / "data" / "fleet_sensor_data.csv"))
            agent = MaintenanceAgent(model_path, state_path)

            rng = np.random.default_rng(SEED)
            parts, truth = [], {}
            for uid in agent.test_units:
                u = df[df["unit_id"] == uid]
                life = len(u)
                cut = int(rng.integers(int(0.3 * life), life))
                parts.append(u.iloc[:cut])
                truth[uid] = life - cut
            snap = pd.concat(parts, ignore_index=True)
            scan_results = agent.scan_fleet(snap)
            scan_report = agent.report(scan_results, truth)
            scan_orders = agent.work_orders(scan_results)

            _WARM["4-3"] = {
                "agent": agent,
                "df": df,
                "scan_results": scan_results,
                "scan_report": scan_report,
                "scan_orders": scan_orders,
                "add_features": add_features,
                "RISK_POLICY": RISK_POLICY,
                "pd": pd,
                "replay_memo": {},
            }
        finally:
            if str(src_dir) in sys.path:
                sys.path.remove(str(src_dir))
            _cleanup_local_modules()
    return _WARM["4-3"]


def warm_up_caches() -> None:
    """Pre-warm heavy ML/CV models in the background so user clicks return in <150 ms."""
    try:
        _get_warm_passenger_demand(AGENTS_SRC / "agent_2" / "passenger_demand_agent" / "passenger_demand_agent")
    except Exception:
        pass
    try:
        _get_warm_crowd(AGENTS_SRC / "agent_2" / "crowd_management_agent")
    except Exception:
        pass
    try:
        _get_warm_aircraft_maint(AGENTS_SRC / "agent_4" / "aircraft_maintenance_agent" / "aircraft_maintenance_agent")
    except Exception:
        pass


def run_agent(agent_id: str, payload: Dict[str, Any] | None = None) -> Dict[str, Any]:
    payload = payload or {}
    agent = get_subagent(agent_id)
    if not agent:
        return {"ok": False, "error": f"Unknown agent id: {agent_id}"}
    if agent["status"] == "pending":
        return {
            "ok": False,
            "pending": True,
            "error": f"{agent['name']} has not been uploaded yet (awaiting ZIP file).",
        }

    runner = agent["runner"]
    entry = AGENTS_SRC / agent["entry_file"]
    src_dir = AGENTS_SRC / agent["source_dir"]
    mode = payload.get("mode", "demo")
    query = (payload.get("query") or "").strip()
    params = payload.get("params") or {}
    gemini_key = (payload.get("gemini_api_key") or os.environ.get("GEMINI_API_KEY") or "").strip()

    result: Dict[str, Any] = {
        "agent_id": agent_id,
        "name": agent["name"],
        "mode": mode,
        "artifacts": [],
    }

    if runner == "python_script":
        res = _run_inprocess_script(entry, cwd=entry.parent)
        result.update(res)

    elif runner == "python_demo_flag":
        res = _run_inprocess_script(entry, cwd=entry.parent, argv=["--demo"])
        result.update(res)

    elif runner == "passenger_demand":
        if mode == "test":
            res = _run_subprocess([PYTHON_EXE, "-m", "pytest", "-v"], cwd=src_dir)
            result.update(res)
        else:
            horizon = int(params.get("horizon", 24))
            route = str(params.get("route", "")).strip()

            def _exec_pd():
                w = _get_warm_passenger_demand(src_dir)
                key = (horizon, route)
                if key not in w["memo"]:
                    w["memo"][key] = _build_pd_memo(w["agent"], w["hist"], w["to_frame"], w["pd"], horizon=horizon, route=route)
                print(w["memo"][key])

            res = _run_inprocess_callable(_exec_pd, cwd=src_dir)
            result.update(res)
            metrics_file = src_dir / "outputs" / "metrics.json"
            if metrics_file.exists():
                try:
                    result["structured"] = json.loads(metrics_file.read_text(encoding="utf-8"))
                except Exception:
                    pass
            plot_src = src_dir / "outputs" / "actual_vs_predicted.png"
            if plot_src.exists():
                dest = ARTIFACTS_DIR / "passenger_demand_actual_vs_predicted.png"
                if not dest.exists():
                    dest.write_bytes(plot_src.read_bytes())
                result["artifacts"].append({
                    "title": "Model Validation: Actual vs Predicted Demand",
                    "url": f"/api/artifacts/{dest.name}",
                })

    elif runner == "public_transport_route":
        if mode == "test":
            res = _run_subprocess([PYTHON_EXE, "-m", "pytest", "-v"], cwd=src_dir)
            result.update(res)
        else:
            origin = str(params.get("origin", "Kengeri"))
            dest = str(params.get("destination", "Jayanagar"))
            t_mode = str(params.get("mode", "all"))
            chart_path = ARTIFACTS_DIR / "karnataka_route_analytics.png"

            def _exec_pt():
                import asyncio
                from app.core.agent import task_agent
                from app.storage.transit_db import find_bangalore_journeys, transit_db

                spec = importlib.util.spec_from_file_location("kt_cli_mod", str(src_dir / "run_cli.py"))
                kt_cli = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(kt_cli)

                transit_db.reset()
                summary = transit_db.get_network_summary()
                print(f"=== {summary['network_name']} ===")
                print(f"Coverage: {summary['route_count']} routes | {summary['stop_count']} stops | Overcrowded: {', '.join(summary['overcrowded_routes'])}")

                if mode == "optimize" or query:
                    goal = query or "Optimize BMTC routes 500D and 226M with Namma Metro PURPLE and GREEN lines to reduce crowding and missed transfers"
                    task = asyncio.run(task_agent.create_and_start_task(goal=goal, auto_execute=True))
                    print(f"\nTask Status: {task.status.value} | Verification: {task.verification.status.value}")
                    for idx, st in enumerate(task.steps, 1):
                        print(f"  Step {idx}: {st.tool_name} -> {st.status.value}")
                    print("\n" + (task.final_response or ""))

                res_j = find_bangalore_journeys(
                    origin_query=origin,
                    destination_query=dest,
                    routes=transit_db.network.get("routes", {}),
                    stops=transit_db.network.get("stops", {}),
                    mode_filter=t_mode,
                )
                if res_j.get("found") and res_j.get("journeys"):
                    print(f"\nMulti-Modal Journeys ({res_j['origin_resolved']} -> {res_j['destination_resolved']}):")
                    for i, j in enumerate(res_j["journeys"][:5], 1):
                        sf = "Step-Free" if j.get("step_free") else "Stairs/Transfer"
                        print(f"  {i}. [{j['type']}] {j['summary']} | {j['total_time_min']} min (wait {j.get('wait_time_min', 0)}m, {j['transfers']} transfer, {sf})")
                    kt_cli.plot_journey_comparison(res_j["origin_resolved"], res_j["destination_resolved"], res_j["journeys"], chart_path)

            res = _run_inprocess_callable(_exec_pt, cwd=src_dir)
            result.update(res)
            if chart_path.exists():
                result["artifacts"].append({
                    "title": f"Karnataka Transit Analytics ({origin} -> {dest})",
                    "url": f"/api/artifacts/{chart_path.name}?t={int(time.time())}",
                })

    elif runner == "crowd_management":
        if mode == "test":
            res = _run_subprocess([PYTHON_EXE, "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=src_dir)
            result.update(res)
        else:
            scenario = str(params.get("scenario", "train_delay"))
            steps = int(params.get("steps", 8))
            chart_path = ARTIFACTS_DIR / "crowd_analytics.png"

            def _exec_cm():
                warm = _get_warm_crowd(src_dir)
                ag = warm["agent"]
                vis = warm["vision"]["rush"]
                ag.apply_scenario(scenario)
                history = [ag.snapshot()]
                actions_taken = []
                for _ in range(steps):
                    snap = ag.step(dt_min=1.0)
                    history.append(snap)
                    if snap.get("last_action"):
                        actions_taken.append((snap["sim_minute"], snap["last_action"]))
                warm["chart_fn"](ag, history, chart_path)
                final = ag.snapshot()
                print(f"=== CROWD MANAGEMENT SYSTEM AGENT ({scenario}) ===")
                print(f"OpenCV Vision Check (rush): detected {vis['detected_in_frame']} pax in FOV -> est. {vis['estimated_zone_passengers']} pax in zone")
                print(f"Initial Peak Density: {history[0]['peak_density']} pax/m2 (LoS {history[0]['overall_los']} / {history[0]['overall_risk']})")
                print(f"Final Peak Density  : {final['peak_density']} pax/m2 (LoS {final['overall_los']} / {final['overall_risk']}) after {steps}m")
                print("\nZone Telemetry & ML 15-Min Forecast:")
                for z in final["zones"]:
                    print(f"  - {z['name']:<22} {z['count']:>3}/{z['capacity']:<3} pax | {z['density']:>5.2f} pax/m2 (LoS {z['los']}) -> 15m ML: {z['forecast_15m_density']:.2f} (LoS {z['forecast_15m_los']})")
                if actions_taken:
                    print("\nVerified AI Interventions Executed:")
                    for t, act in actions_taken:
                        print(f"  [t+{t}m] {act['action']}: {act['description']} (verified -{act['reduction_pct']}%)")

            res = _run_inprocess_callable(_exec_cm, cwd=src_dir)
            result.update(res)
            if chart_path.exists():
                result["artifacts"].append({
                    "title": f"Crowd Density & ML Mitigation Curve ({scenario})",
                    "url": f"/api/artifacts/{chart_path.name}?t={int(time.time())}",
                })

    elif runner == "ticketing_cli":
        if mode == "test":
            res = _run_subprocess([PYTHON_EXE, "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=src_dir)
            result.update(res)
        else:
            commands = (
                [query, "bookings", "quit"]
                if query
                else [
                    "search from Central to Airport",
                    "book 2 tickets for Asha from Central to Airport as student",
                    "bookings",
                    "cancel BK00001",
                    "quit",
                ]
            )
            res = _run_inprocess_script(entry, cwd=src_dir, stdin_text="\n".join(commands) + "\n")
            result.update(res)

    elif runner == "passenger_info":
        q = query or "What is the status of trip T100?"

        def _exec_pi():
            import tools
            if gemini_key:
                try:
                    from agents import handle, MAIN_AGENT_NAME
                    ans = handle(q)
                    print(f"[Mode: Gemini Multi-Agent ({MAIN_AGENT_NAME})]")
                    print(ans)
                    return
                except Exception as exc:
                    print(f"[Gemini fallback to Local Tools: {exc}]")

            print("[Mode: Deterministic Local Multi-Agent Tools]")
            low = q.lower()
            pnr_m = re.search(r"\b(pnr\d+)\b", low)
            trip_m = re.search(r"\b(t\d+)\b", low)
            if "cancel" in low and pnr_m:
                out = {"agent": "BookingAgent", "result": tools.cancel_booking(pnr_m.group(1).upper(), confirmed=("confirm" in low))}
            elif pnr_m:
                name_m = re.search(r"for\s+([a-zA-Z ]+)", q)
                name = name_m.group(1).strip() if name_m else "Asha Rao"
                out = {"agent": "BookingAgent", "result": tools.get_booking(pnr_m.group(1).upper(), name)}
            elif trip_m or any(w in low for w in ("status", "delay", "platform", "arrival", "trip")):
                tid = trip_m.group(1).upper() if trip_m else "T100"
                out = {"agent": "TripStatusAgent", "trip_id": tid, "result": tools.get_trip_status(tid)}
            elif any(w in low for w in ("baggage", "refund", "wheelchair", "accessibility", "policy", "faq")):
                topic = next((w for w in ("baggage", "refund", "accessibility") if w in low), "baggage")
                out = {"agent": "PolicyFAQAgent", "topic": topic, "result": tools.search_faq(topic)}
            else:
                out = {"agent": "EscalationAgent", "result": tools.escalate_to_human(q)}
            print(json.dumps(out, indent=2))

        env = {"GEMINI_API_KEY": gemini_key} if gemini_key else None
        res = _run_inprocess_callable(_exec_pi, cwd=src_dir, extra_env=env)
        result.update(res)

    elif runner == "transport_coordination":
        nr_backend = src_dir / "backend"
        if mode == "test":
            res = _run_subprocess([PYTHON_EXE, "-m", "pytest", "-v"], cwd=nr_backend)
            result.update(res)
        elif mode == "evals":
            def _exec_nr_evals():
                import asyncio
                import importlib
                nr_app_dir = nr_backend / "app"
                pkg = "nammarelay_app"
                if pkg not in sys.modules:
                    sp = importlib.util.spec_from_file_location(pkg, str(nr_app_dir / "__init__.py"), submodule_search_locations=[str(nr_app_dir)])
                    m = importlib.util.module_from_spec(sp)
                    sys.modules[pkg] = m
                    sp.loader.exec_module(m)
                nr_rag = importlib.import_module(f"{pkg}.rag")
                nr_evals = importlib.import_module(f"{pkg}.evals")
                async def _run():
                    await nr_rag.store.ensure_seeded()
                    return await nr_evals.run_eval_suite()
                out = asyncio.run(_run())
                print(f"=== NAMMARELAY EVAL SUITE ({out.get('passed')}/{out.get('total')} PASSED) ===")
                for case in out.get("cases", []):
                    print(f"  [{'PASS' if case.get('passed') else 'FAIL'}] {case.get('name')}: {case.get('detail')}")
            res = _run_inprocess_callable(_exec_nr_evals, cwd=nr_backend)
            result.update(res)
        else:
            origin = str(params.get("origin", "KSR Bengaluru Railway Station"))
            destination = str(params.get("destination", "Whitefield Metro Station"))
            disruption = str(params.get("disruption", "Incoming train delayed 20 minutes before interchange"))
            role = str(params.get("role", "commuter"))

            def _exec_tc():
                import asyncio
                import importlib
                nr_app_dir = nr_backend / "app"
                pkg = "nammarelay_app"
                if pkg not in sys.modules:
                    sp = importlib.util.spec_from_file_location(pkg, str(nr_app_dir / "__init__.py"), submodule_search_locations=[str(nr_app_dir)])
                    m = importlib.util.module_from_spec(sp)
                    sys.modules[pkg] = m
                    sp.loader.exec_module(m)
                nr_rag = importlib.import_module(f"{pkg}.rag")
                nr_schemas = importlib.import_module(f"{pkg}.schemas")
                nr_graph = importlib.import_module(f"{pkg}.agent_graph")

                async def _run():
                    await nr_rag.store.ensure_seeded()
                    req = nr_schemas.CoordinateRequest(
                        prompt=f"Coordinate Train -> Metro -> BMTC Bus transfer from {origin} to {destination}.",
                        origin_text=origin,
                        destination_text=destination,
                        role=role if role in ("commuter", "dispatcher") else "commuter",
                        disruption_signal=disruption or None,
                    )
                    return await nr_graph.run_coordination_pipeline(req)

                plan = asyncio.run(_run())
                print(f"=== NAMMARELAY TRANSPORT COORDINATION AGENT ({plan.run_id}) ===")
                print(f"Route        : {plan.origin.name} -> {plan.destination.name}")
                print(f"Headline     : {plan.headline}")
                print(f"Survival     : {plan.transfer_survival_score}% (Risk: {plan.risk_band}, Auto-Pivot: {plan.auto_pivot_triggered})")
                print(f"Summary      : {plan.plain_summary}")
                print(f"Model / Time : {plan.brain_model_used} | {plan.total_latency_ms} ms")
                print("\nPrimary Multi-Modal Legs:")
                for lg in plan.primary_legs:
                    print(f"  [{lg.leg_index}] {lg.mode:<6} | {lg.line_or_route} | {lg.from_stop} -> {lg.to_stop} ({lg.duration_minutes}m, risk={lg.risk_level})")
                if plan.plan_b_legs:
                    print(f"\nPlan B Backup ({plan.plan_b_headline}):")
                    for lg in plan.plan_b_legs:
                        print(f"  [{lg.leg_index}] {lg.mode:<6} | {lg.line_or_route} | {lg.from_stop} -> {lg.to_stop} ({lg.duration_minutes}m)")
                if plan.dispatcher_recommendation:
                    dr = plan.dispatcher_recommendation
                    print(f"\nDispatcher HITL Gate: {dr.action_type} (hold={dr.hold_minutes}m, riders={dr.estimated_riders_helped}) - {dr.headline}")

            res = _run_inprocess_callable(_exec_tc, cwd=nr_backend)
            result.update(res)

    elif runner == "flight_scheduling":
        if mode == "test":
            res = _run_subprocess([PYTHON_EXE, entry.name, "--test"], cwd=entry.parent)
        else:
            res = _run_inprocess_script(entry, cwd=entry.parent)
        result.update(res)

    elif runner == "air_traffic":
        scenario = str(params.get("scenario", "converging_traffic.json"))
        lookahead = float(params.get("lookahead_min", 10))
        radar_path = ARTIFACTS_DIR / "atc_radar.png"

        def _exec_atc():
            import atc_sim
            data = json.loads((src_dir / "samples" / scenario).read_text(encoding="utf-8"))
            aircraft = data.get("aircraft", [])
            runways = data.get("runways", [])
            weather = data.get("weather", {})
            conflicts = atc_sim.detect_conflicts(aircraft, lookahead_min=lookahead)
            winds = atc_sim.runway_wind(runways, weather)
            arrivals = atc_sim.arrival_sequence(aircraft)

            fig, ax = plt.subplots(figsize=(7.2, 6.0))
            fig.patch.set_facecolor("#FFFBF7")
            ax.set_facecolor("#FFF7EE")
            for r in (20, 40, 60):
                ax.add_patch(plt.Circle((0, 0), r, fill=False, color="#E2CBB5", linestyle="--", linewidth=0.9))
            ax.add_patch(plt.Circle((0, 0), 10, fill=False, color="#EA580C", linestyle=":", linewidth=1.2))
            for st in weather.get("storm_cells", []):
                cx, cy = st.get("x_nm", 0), st.get("y_nm", 0)
                rad = st.get("radius_nm", 8)
                ax.add_patch(plt.Circle((cx, cy), rad, color="#DC2626", alpha=0.14))
                ax.text(cx, cy, "STORM", color="#B91C1C", fontsize=8, ha="center", va="center", fontweight="bold")
            conflict_cs = {cs for c in conflicts for cs in c["pair"]}
            for ac in (atc_sim.normalize(x) for x in aircraft):
                x1, y1, alt = ac["x_nm"], ac["y_nm"], ac["altitude_ft"]
                x2, y2, _ = atc_sim.position_at(ac, 180)
                is_emerg = ac["squawk"] in ("7700", "7600")
                col = "#B91C1C" if is_emerg else "#DC2626" if ac["callsign"] in conflict_cs else "#EA580C"
                ax.plot([x1, x2], [y1, y2], color=col, linewidth=1.8, alpha=0.85)
                ax.scatter([x1], [y1], color=col, s=55, zorder=4)
                ax.annotate(f"{ac['callsign']}\nFL{round(alt/100)} {ac['speed_kt']}kt", (x1, y1),
                            textcoords="offset points", xytext=(6, 4), fontsize=7.5, color="#1C1917", fontweight="semibold")
            ax.scatter([0], [0], marker="*", s=160, color="#EA580C", zorder=5)
            ax.set_xlim(-65, 65); ax.set_ylim(-65, 65); ax.set_aspect("equal")
            ax.grid(True, color="#F0E2D4", linewidth=0.7)
            ax.set_title(f"ATC Sector Radar ({data.get('airport', 'SECTOR')}) — 3 min Lookahead", color="#1C1917", fontweight="bold")
            ax.set_xlabel("East (nm)"); ax.set_ylabel("North (nm)")
            fig.tight_layout()
            fig.savefig(radar_path, dpi=130)

            print(f"=== AIR TRAFFIC MANAGEMENT REPORT ({scenario}) ===")
            print(f"Aircraft tracked: {len(aircraft)} | Conflicts detected: {len(conflicts)}")
            for c in conflicts:
                print(f"  [{c['severity']}] {c['pair'][0]} vs {c['pair'][1]} -> LOS in {c['time_to_loss_of_separation_s']}s (min {c['min_horizontal_nm']} nm, {c['vertical_ft_at_closest']} ft)")
            print("\nRunway Wind Analysis:")
            for w in winds:
                print(f"  RWY {w['runway']}: headwind {w['headwind_kt']} kt | crosswind {w['crosswind_kt']} kt -> {w['status']}")
            if arrivals:
                print("\nArrival Sequence (Wake-Spaced):")
                for a in arrivals:
                    em = " [EMERGENCY]" if a["emergency"] else ""
                    print(f"  #{a['number']} {a['callsign']} ({a['type']}/{a['wake']}){em}: ETA {a['eta_min']}m -> Slot {a['landing_slot_min']}m (delay {a['delay_min']}m, {a['suggested_absorption']})")

        res = _run_inprocess_callable(_exec_atc, cwd=src_dir)
        result.update(res)
        if radar_path.exists():
            result["artifacts"].append({
                "title": f"Sector Radar View ({scenario})",
                "url": f"/api/artifacts/{radar_path.name}?t={int(time.time())}",
            })

    elif runner == "aircraft_maintenance":
        unit_id = str(params.get("unit_id", "U0001"))
        if mode == "test":
            res = _run_subprocess([PYTHON_EXE, "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=src_dir)
            result.update(res)
        elif mode == "briefing":
            brief_p = src_dir / "outputs" / "briefing.md"
            if brief_p.exists():
                result.update({"ok": True, "exit_code": 0, "stdout": brief_p.read_text(encoding="utf-8", errors="replace"), "stderr": "", "duration_ms": 2})
            else:
                res = _run_subprocess([PYTHON_EXE, "main.py", "briefing"], cwd=src_dir)
                result.update(res)
        elif mode == "replay":
            dest = ARTIFACTS_DIR / f"aircraft_replay_{unit_id}.png"

            def _exec_replay():
                w = _get_warm_aircraft_maint(src_dir)
                ag, df = w["agent"], w["df"]
                u = w["add_features"](df[df["unit_id"] == unit_id])
                prob, rul = ag.predict_rows(u)
                risk = [ag.classify_risk(p, r) for p, r in zip(prob, rul)]
                life = int(u["cycle"].max())
                first = next((int(c) for c, r in zip(u["cycle"], risk) if r in ("HIGH", "CRITICAL")), None)
                comp = u["component"].iloc[0]
                print(f"Unit {unit_id} ({comp}) failed at cycle {life}.")
                if first:
                    print(f"Agent first raised HIGH/CRITICAL at cycle {first} -> {life - first} cycles of warning.")
                else:
                    print("Agent never raised HIGH/CRITICAL for this unit.")
                fig, ax = plt.subplots(2, 1, figsize=(8.5, 5.4), sharex=True)
                ax[0].plot(u["cycle"], prob, color="#ea580c")
                ax[0].axhline(w["RISK_POLICY"]["HIGH"][0], ls="--", c="grey")
                ax[0].set_ylabel("P(fail <= 30 cycles)")
                ax[1].plot(u["cycle"], u["rul"].clip(upper=150), label="true RUL (capped)")
                ax[1].plot(u["cycle"], rul, color="#ea580c", label="predicted RUL")
                ax[1].legend(); ax[1].set_ylabel("RUL (cycles)")
                for a in ax:
                    if first:
                        a.axvline(first, color="#dc2626", ls=":")
                ax[1].set_xlabel("flight cycle")
                fig.suptitle(f"Replay: {unit_id} ({comp})")
                fig.tight_layout()
                fig.savefig(dest, dpi=120)

            res = _run_inprocess_callable(_exec_replay, cwd=src_dir)
            result.update(res)
            if dest.exists():
                result["artifacts"].append({
                    "title": f"Unit Failure Replay ({unit_id})",
                    "url": f"/api/artifacts/{dest.name}?t={int(time.time())}",
                })
        else:
            dest = ARTIFACTS_DIR / "aircraft_risk_distribution.png"

            def _exec_scan():
                w = _get_warm_aircraft_maint(src_dir)
                results, report, orders, pd = w["scan_results"], w["scan_report"], w["scan_orders"], w["pd"]
                if not dest.exists():
                    counts = pd.Series([r.risk for r in results]).value_counts()
                    ax = counts.reindex(["LOW", "MEDIUM", "HIGH", "CRITICAL"]).fillna(0).plot(
                        kind="bar", color=["#059669", "#d97706", "#ea580c", "#dc2626"]
                    )
                    ax.set_title("Fleet Risk Distribution")
                    ax.set_ylabel("Components")
                    plt.tight_layout()
                    plt.savefig(dest, dpi=120)
                print("\n".join(report.splitlines()[:36]))
                print(f"\n... full report: outputs/fleet_report.txt | {len(orders)} work orders created")

            res = _run_inprocess_callable(_exec_scan, cwd=src_dir)
            result.update(res)
            if dest.exists():
                result["artifacts"].append({
                    "title": "Fleet Risk Distribution",
                    "url": f"/api/artifacts/{dest.name}?t={int(time.time())}",
                })

    elif runner == "airport_security":
        def _exec_sec():
            from threat_db import BEHAVIOR_INDICATORS, ESCALATION_PROTOCOLS, PROHIBITED_ITEMS, SEVERITY_ORDER
            samples = src_dir / "samples"
            if query:
                text, source_name = query, "Custom Officer / Bag Input"
            elif mode == "unattended":
                text, source_name = (samples / "incident_unattended_bag.txt").read_text(encoding="utf-8"), "Unattended Bag Incident Report"
            elif mode == "routine":
                text, source_name = (samples / "manifest_routine.txt").read_text(encoding="utf-8"), "Routine Traveller Bag Manifest"
            else:
                text, source_name = (samples / "manifest_suspicious.txt").read_text(encoding="utf-8"), "Suspicious Bag Manifest + X-Ray Sample"

            lines = [l.strip() for l in text.splitlines() if l.strip()]
            findings = []
            max_sev = "NONE"

            def bump(sev):
                nonlocal max_sev
                if sev in SEVERITY_ORDER and SEVERITY_ORDER.index(sev) > SEVERITY_ORDER.index(max_sev):
                    max_sev = sev

            for line in lines:
                low = line.lower()
                for key, rule in PROHIBITED_ITEMS.items():
                    if key.replace("_", " ") in low or any(alias in low for alias in rule["aliases"]):
                        sev = rule["severity"]
                        m_ml = re.search(r"(\d+(?:\.\d+)?)\s*ml", low)
                        if key == "liquid" and m_ml:
                            sev = "NONE" if float(m_ml.group(1)) <= 100 else "LOW"
                        m_mah = re.search(r"(\d+(?:\.\d+)?)\s*mah", low)
                        m_wh = re.search(r"(\d+(?:\.\d+)?)\s*wh", low)
                        if key == "lithium_battery" and (m_mah or m_wh):
                            wh = float(m_wh.group(1)) if m_wh else float(m_mah.group(1)) * 3.7 / 1000.0
                            sev = "NONE" if wh <= 100 else "LOW" if wh <= 160 else "MEDIUM"
                        bump(sev)
                        findings.append({"item": line, "rule": key, "category": rule["category"], "severity": sev, "action": rule["action"]})
                for ind, bsev in BEHAVIOR_INDICATORS.items():
                    clean_sev = bsev.split()[0]
                    if ind in low or (ind == "unattended bag" and "unattended" in low):
                        bump(clean_sev)
                        findings.append({"item": line, "rule": f"behavior:{ind}", "category": "Behaviour Indicator", "severity": clean_sev, "action": "Assess observable behaviour only."})

            level = "CLEAR" if max_sev == "NONE" else max_sev
            proto = ESCALATION_PROTOCOLS[level]
            print(f"=== AIRPORT SECURITY SCREENING REPORT ({source_name}) ===")
            print(f"THREAT LEVEL : {level}")
            print(f"SUMMARY      : {proto['summary']}")
            print("\nINPUT LINES:")
            for l in lines:
                print(f"  - {l}")
            print("\nFINDINGS:")
            if findings:
                for f in findings:
                    print(f"  [{f['severity']}] {f['item']} -> {f['category']} ({f['rule']})")
                    print(f"           Action: {f['action']}")
            else:
                print("  No prohibited items or risk indicators matched.")
            print("\nESCALATION PROTOCOL:")
            for st in proto["steps"]:
                print(f"  * {st}")
            if proto["notify"]:
                print("NOTIFY       :", ", ".join(proto["notify"]))

        res = _run_inprocess_callable(_exec_sec, cwd=src_dir)
        result.update(res)
        if not query and mode == "suspicious":
            xray_src = src_dir / "samples" / "xray_bag.png"
            if xray_src.exists():
                dest = ARTIFACTS_DIR / "security_xray_bag.png"
                if not dest.exists():
                    dest.write_bytes(xray_src.read_bytes())
                result["artifacts"].append({
                    "title": "Sample Baggage X-Ray Scan (xray_bag.png)",
                    "url": f"/api/artifacts/{dest.name}",
                })

    elif runner == "flight_route":
        origin = str(params.get("origin", "BLR")).upper()
        dest = str(params.get("destination", "DEL")).upper()
        obj = str(params.get("objective", "fuel")).lower()
        ac = str(params.get("aircraft", "A320")).upper()
        q = query or f"Optimize route from {origin} to {dest} for {obj} using {ac}"

        def _exec_fr():
            import tools
            if mode == "airports":
                print(json.dumps({"airports": tools.list_airports()}, indent=2))
                return
            if mode == "compare":
                print(json.dumps({o: tools.optimize_route(origin, dest, o, ac) for o in ("distance", "time", "fuel", "cost")}, indent=2))
                return
            if gemini_key and q and mode == "query":
                try:
                    from agents import handle, MAIN_AGENT_NAME
                    ans = handle(q)
                    print(f"[Mode: Gemini Multi-Agent ({MAIN_AGENT_NAME})]")
                    print(ans)
                    return
                except Exception as exc:
                    print(f"[Gemini fallback to Local Tools: {exc}]")

            o_use, d_use, obj_use, ac_use = origin, dest, obj, ac
            codes = re.findall(r"\b(BLR|BOM|DEL|HYD|MAA|CCU|COK|AMD|GOI|DXB|SIN)\b", q.upper())
            if len(codes) >= 2:
                o_use, d_use = codes[0], codes[1]
            for cand in ("distance", "time", "fuel", "cost"):
                if cand in q.lower():
                    obj_use = cand
            for cand_ac in ("A320", "B737", "A350"):
                if cand_ac in q.upper():
                    ac_use = cand_ac

            print("[Mode: Deterministic Local Multi-Agent Tools (Dijkstra + Weather + Airspace)]")
            res_obj = tools.optimize_route(o_use, d_use, obj_use, ac_use)
            if "route" in res_obj:
                res_obj["weather_summary"] = tools.get_route_weather(res_obj["route"])
                res_obj["airspace_check"] = tools.check_airspace(res_obj["route"])
            print(json.dumps(res_obj, indent=2))

        env = {"GEMINI_API_KEY": gemini_key} if gemini_key else None
        res = _run_inprocess_callable(_exec_fr, cwd=src_dir, extra_env=env)
        result.update(res)

    elif runner == "ship_nav":
        if query:
            res = _run_inprocess_script(entry, cwd=entry.parent, stdin_text=f"{query}\nexit\n")
        else:
            res = _run_inprocess_script(entry, cwd=entry.parent, argv=["--demo"])
        result.update(res)

    elif runner == "container_track":
        if query:
            res = _run_inprocess_script(entry, cwd=entry.parent, stdin_text=f"{query}\nexit\n")
        else:
            res = _run_inprocess_script(entry, cwd=entry.parent, argv=["--demo"])
        result.update(res)

    elif runner == "maritime_notebook":
        wave = float(params.get("wave_height_m", 3.0))
        wind = float(params.get("wind_speed_kn", 20))
        temp = float(params.get("engine_temp_c", 90))
        bilge = float(params.get("bilge_water_cm", 5))
        nb_mode = mode if mode in ("calm", "dangerous") else "custom"

        def _exec_nb():
            nb = json.loads((src_dir / "maritime_safety_agent.ipynb").read_text(encoding="utf-8"))
            ns: Dict[str, Any] = {}
            exec("".join(nb["cells"][1]["source"]), ns)
            if nb_mode == "calm":
                exec("".join(nb["cells"][3]["source"]), ns)
            elif nb_mode == "dangerous":
                exec("".join(nb["cells"][5]["source"]), ns)
            else:
                ag = ns["MaritimeSafetyAgent"]()
                ship = ns["ShipData"](
                    ship_name="MV Custom Vessel",
                    wave_height_m=wave,
                    wind_speed_kn=wind,
                    visibility_nm=5.0,
                    engine_temp_c=temp,
                    oil_pressure_bar=3.0,
                    hull_leak=(bilge > 20),
                    bilge_water_cm=bilge,
                    smoke_detected=False,
                    water_depth_m=40,
                    ship_draft_m=10,
                    in_piracy_zone=False,
                    nearby_vessels=[ns["NearbyVessel"]("MV Horizon", 4.0, 10.0)],
                )
                ag.report(ship)

        res = _run_inprocess_callable(_exec_nb, cwd=src_dir)
        result.update(res)

    elif runner == "ship_fuel":
        if mode == "test":
            res = _run_subprocess([PYTHON_EXE, "-m", "unittest", "-v"], cwd=src_dir)
        else:
            eta = int(params.get("eta", 180))
            res = _run_inprocess_script(entry, cwd=src_dir, argv=["--eta", str(eta)])
        result.update(res)

    elif runner == "ship_weather":
        if mode == "test":
            res = _run_subprocess([PYTHON_EXE, "-m", "unittest", "-v"], cwd=src_dir)
        else:
            speed = float(params.get("speed", 14))
            argv = ["--speed", str(speed)] + ([] if mode == "live" else ["--demo"])
            if mode == "live":
                res = _run_subprocess([PYTHON_EXE, "agent.py"] + argv, cwd=src_dir)
            else:
                res = _run_inprocess_script(entry, cwd=src_dir, argv=argv)
        result.update(res)

    elif runner == "agent6_module":
        mod_key = agent["module_key"]
        chart_path = ARTIFACTS_DIR / f"agent6_{mod_key}.png"
        if mode == "pipeline":
            res = _run_inprocess_script(src_dir / "delivery_optimization_agent.py", cwd=src_dir)
            result.update(res)
        else:
            def _exec_a6():
                from delivery_optimization_agent import Delivery, DeliveryOptimizationAgent
                from demand_forecasting_agent import DemandForecastingAgent
                from freight_management_agent import FreightManagementAgent
                from fuel_cost_optimization_agent import FuelCostOptimizationAgent
                from inventory_management_agent import InventoryManagementAgent
                from last_mile_delivery_agent import LastMileDeliveryAgent
                from package_tracking_agent import PackageTrackingAgent
                from supply_chain_coordination_agent import SupplyChainCoordinationAgent
                from vehicle_allocation_agent import VehicleAllocationAgent
                from warehouse_management_agent import WarehouseManagementAgent

                save_path = str(chart_path)
                out: Dict[str, Any] = {}
                if mod_key == "delivery":
                    stops = [Delivery("B", 20, 0, 0.4), Delivery("A", 10, 5, 1.0), Delivery("C", 5, -5, 1.0), Delivery("D", -8, 0, 1.0)]
                    ag = DeliveryOptimizationAgent(depot=(0, 0), speed_kmph=40.0)
                    plan = ag.schedule(stops)
                    ag.plot(stops, plan, save_path=save_path)
                    out = {"depot": [0, 0], "speed_kmph": 40.0, "schedule": plan}
                elif mod_key == "warehouse":
                    slots = {"S1_Dock": 5, "S2_AisleA": 10, "S3_AisleB": 20, "S4_Back": 35}
                    picks = {"fast_sku": 50, "mid_sku": 18, "seasonal_sku": 8, "slow_sku": 2}
                    wh = WarehouseManagementAgent(slots)
                    assigned = wh.assign(picks)
                    wh.plot(picks, save_path=save_path)
                    out = {"slot_assignment": assigned, "pick_order": wh.pick_list(["slow_sku", "fast_sku", "mid_sku"])}
                elif mod_key == "last_mile":
                    parcels = [("P1", 10, 5), ("P2", 20, 0), ("P3", 5, -5), ("P4", -8, 0), ("P5", -4, 9), ("P6", 12, 11)]
                    lm = LastMileDeliveryAgent(hub=(0, 0), couriers=2, capacity=4)
                    routes = lm.plan(parcels)
                    lm.plot(parcels, routes, save_path=save_path)
                    out = {"couriers": 2, "routes": routes}
                elif mod_key == "inventory":
                    sales = [10, 11, 12, 13, 14, 9, 15]
                    inv = InventoryManagementAgent(lead_time_days=5, safety_days=2, cover_days=14)
                    req = inv.requirement(sales, on_hand=50)
                    inv.plot(sales, on_hand=50, days=20, save_path=save_path)
                    out = {"on_hand": 50, "requirement": req}
                elif mod_key == "demand":
                    history = [8, 9, 10, 11, 12, 13, 14, 9, 10, 11, 12, 13, 14, 15]
                    df = DemandForecastingAgent()
                    fc = df.forecast(history, first_weekday=0, days=7)
                    df.plot(history, first_weekday=0, days=7, save_path=save_path)
                    out = {"history_days": len(history), "forecast_next_7_days": fc}
                elif mod_key == "freight":
                    carriers = {
                        "Economy_Rail": {"rate_per_kg_km": 0.001, "days_per_1000km": 5, "max_kg": 5000},
                        "Express_Road": {"rate_per_kg_km": 0.0025, "days_per_1000km": 2, "max_kg": 4000},
                        "Air_Cargo": {"rate_per_kg_km": 0.006, "days_per_1000km": 0.5, "max_kg": 1500},
                    }
                    fm = FreightManagementAgent(carriers)
                    booked = fm.book("SHP-101", kg=600, km=1200, max_days=3)
                    fm.plot(kg=600, km=1200, max_days=3, save_path=save_path)
                    out = {"shipment_id": "SHP-101", "booking": booked}
                elif mod_key == "supply_chain":
                    suppliers = {"S1": {"item": "widget", "price": 10, "lead_days": 5}, "S2": {"item": "widget", "price": 12, "lead_days": 2}}
                    transporters = {"T1": {"cost_per_unit": 1, "transit_days": 4}, "T2": {"cost_per_unit": 3, "transit_days": 1}}
                    sc = SupplyChainCoordinationAgent(suppliers, transporters)
                    plan = sc.plan("widget", qty=180, need_by_days=5)
                    sc.plot("widget", qty=180, need_by_days=5, save_path=save_path)
                    out = {"sourcing_plan": plan}
                elif mod_key == "package_tracking":
                    pt = PackageTrackingAgent()
                    pt.log("PKG-901", "picked_up", "Mumbai Hub", 0)
                    pt.log("PKG-901", "in_transit", "Pune Linehaul", 6)
                    pt.log("PKG-901", "out_for_delivery", "Bengaluru South", 20)
                    pt.log("PKG-901", "delivered", "Customer Doorstep", 24)
                    pt.plot("PKG-901", save_path=save_path)
                    out = {"parcel_id": "PKG-901", "latest": pt.status("PKG-901"), "delayed_at_30h": pt.is_delayed("PKG-901", 30)}
                elif mod_key == "fuel_cost":
                    fc = FuelCostOptimizationAgent()
                    routes = {"Inner_Ring_Jam": {"km": 100, "traffic": 1.55}, "Expressway_Clear": {"km": 120, "traffic": 1.0}, "Highway_Detour": {"km": 135, "traffic": 1.05}}
                    best = fc.cheapest_route(routes, km_per_litre=10, price_per_litre=102)
                    fc.plot(best, save_path=save_path)
                    out = best
                elif mod_key == "vehicle_allocation":
                    vehicles = {"Van_A": 500, "Mini_B": 1000, "Truck_C": 3000, "Heavy_D": 5000}
                    demands = {"Order_1": 2400, "Order_2": 850, "Order_3": 420, "Order_4": 4800}
                    va = VehicleAllocationAgent(vehicles)
                    alloc = va.allocate(demands)
                    va.plot(demands, alloc, save_path=save_path)
                    out = alloc
                print(json.dumps(out, indent=2))

            res = _run_inprocess_callable(_exec_a6, cwd=src_dir)
            result.update(res)
            if chart_path.exists():
                result["artifacts"].append({
                    "title": f"{agent['name']} — Matplotlib Chart",
                    "url": f"/api/artifacts/{chart_path.name}?t={int(time.time())}",
                })

    elif runner == "multiagent_transport":
        agent_idx = str(agent.get("agent_index", 1))
        if mode == "test":
            res = _run_subprocess([PYTHON_EXE, "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=src_dir)
        elif mode == "full":
            res = _run_inprocess_script(src_dir / "main.py", cwd=src_dir, argv=["--minutes", "240"])
        else:
            res = _run_inprocess_script(src_dir / "run_agent.py", cwd=src_dir, argv=[agent_idx])
        result.update(res)

    elif runner == "route_planning":
        if mode == "test":
            res = _run_subprocess([PYTHON_EXE, "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=src_dir)
        else:
            q = query or "fastest route from Koramangala to Airport"
            res = _run_inprocess_script(src_dir / "main.py", cwd=src_dir, argv=[q])
        result.update(res)

    elif runner == "emergency_system":
        def _exec_em():
            import app as em_app
            client = em_app.app.test_client()
            if mode == "demo":
                client.post("/api/demo")
            state = client.get("/api/state").get_json()
            print(json.dumps({
                "units_total": len(state.get("units", [])),
                "incidents_total": len(state.get("incidents", [])),
                "incidents": state.get("incidents", [])[:6],
                "recent_logs": state.get("log", [])[:8],
            }, indent=2))

        res = _run_inprocess_callable(_exec_em, cwd=src_dir / "backend")
        result.update(res)

    else:
        result.update({"ok": False, "stderr": f"Unsupported runner: {runner}", "duration_ms": 0})

    ok = bool(result.get("ok"))
    summary = result.get("stdout", "").splitlines()[0] if result.get("stdout") else result.get("stderr", "")
    record_run_status(agent_id, ok, int(result.get("duration_ms", 0)), summary or ("OK" if ok else "Failed"))
    return result


def _extract_error_reason(res: Dict[str, Any]) -> str:
    if res.get("error"):
        return str(res["error"])
    stderr = (res.get("stderr") or "").strip()
    if stderr:
        lines = [ln.strip() for ln in stderr.splitlines() if ln.strip()]
        if lines:
            return lines[-1][:260]
    stdout = (res.get("stdout") or "").strip()
    if stdout:
        lines = [ln.strip() for ln in stdout.splitlines() if ln.strip()]
        if lines:
            return f"Exited with code {res.get('returncode', 1)}: {lines[-1][:220]}"
    return f"Agent exited with non-zero code ({res.get('returncode', 1)})"


def run_health_check() -> Dict[str, Any]:
    """Run a quick live verification sweep on all uploaded agents and return full diagnostics."""
    t0 = time.perf_counter()
    results = []
    failures = []
    for agent in get_subagents():
        if agent["status"] != "available":
            continue
        payload: Dict[str, Any] = {"mode": "demo"}
        if agent["runner"] == "passenger_demand":
            payload = {"mode": "predict", "params": {"horizon": 6}}
        elif agent["runner"] == "public_transport_route":
            payload = {"mode": "journey", "params": {"origin": "Kengeri", "destination": "Jayanagar", "mode": "all"}}
        elif agent["runner"] == "crowd_management":
            payload = {"mode": "scenario", "params": {"scenario": "train_delay", "steps": 6}}
        elif agent["runner"] == "transport_coordination":
            payload = {
                "mode": "coordinate",
                "params": {
                    "origin": "KSR Bengaluru Railway Station",
                    "destination": "Indiranagar",
                    "disruption": "Incoming train delayed 20 minutes before interchange",
                    "role": "commuter",
                },
            }
        elif agent["runner"] in ("passenger_info", "flight_route", "route_planning"):
            payload = {"mode": "query"}
        elif agent["runner"] == "air_traffic":
            payload = {"mode": "scenario", "params": {"scenario": "converging_traffic.json"}}
        elif agent["runner"] == "aircraft_maintenance":
            payload = {"mode": "scan"}
        elif agent["runner"] == "airport_security":
            payload = {"mode": "suspicious"}
        elif agent["runner"] == "maritime_notebook":
            payload = {"mode": "calm"}
        elif agent["runner"] == "ship_weather":
            payload = {"mode": "demo", "params": {"speed": 14}}

        try:
            res = run_agent(agent["id"], payload)
        except Exception as exc:
            res = {
                "ok": False,
                "duration_ms": 0,
                "error": f"{type(exc).__name__}: {exc}",
                "stderr": traceback.format_exc(),
                "stdout": "",
            }

        ok = bool(res.get("ok"))
        entry: Dict[str, Any] = {
            "id": agent["id"],
            "name": agent["name"],
            "category_id": agent["category_id"],
            "entry_file": agent.get("entry_file"),
            "ok": ok,
            "duration_ms": res.get("duration_ms", 0),
        }
        if ok:
            stdout = (res.get("stdout") or "").strip()
            entry["summary"] = stdout.splitlines()[0][:140] if stdout else "OK"
        else:
            err_msg = _extract_error_reason(res)
            entry["error"] = err_msg
            entry["stderr"] = (res.get("stderr") or "")[-1800:]
            entry["stdout"] = (res.get("stdout") or "")[-900:]
            failures.append(entry)

        results.append(entry)

    passed = sum(1 for r in results if r["ok"])
    return {
        "checked": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "total_duration_ms": int((time.perf_counter() - t0) * 1000),
        "failures": failures,
        "results": results,
    }
