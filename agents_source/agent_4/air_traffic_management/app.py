"""Streamlit UI for the Air Traffic Management agent.

Run:  python -m streamlit run app.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

import atc_sim
from atc_agent import read_log, run_agent

SAMPLES = Path(__file__).parent / "samples"
SAMPLE_FILES = {
    "Converging traffic (en-route conflict)": "converging_traffic.json",
    "Arrival rush (sequencing and wake)": "arrival_rush.json",
    "Storm and medical emergency": "storm_emergency.json",
}
SAMPLE_REQUESTS = {
    "converging_traffic.json": "Check the sector for conflicts and hand AER51 to Approach.",
    "arrival_rush.json": "Six arrivals for runway 27. Build a safe sequence and tell me how to absorb the delays.",
    "storm_emergency.json": "NRD15 has a medical emergency. Get it down first, pick a safe runway, "
                            "and keep everyone clear of the storm cell.",
}
STATUS_STYLE = {
    "NORMAL": "#1b7f3b", "BUSY": "#4a7ab8", "CONFLICT": "#c0392b", "EMERGENCY": "#7b0000",
}
PHASE_COLOR = alt.Scale(domain=["arrival", "departure", "overflight", "cruise"],
                        range=["#378ADD", "#1D9E75", "#888780", "#888780"])


def radar(aircraft: list[dict], title: str, lookahead_min: float = 3) -> alt.Chart:
    rows, vecs = [], []
    for a in (atc_sim.normalize(x) for x in aircraft):
        x2, y2, _ = atc_sim.position_at(a, lookahead_min * 60)
        emerg = a["squawk"] in ("7700", "7600", "7500")
        label = f"{a['callsign']} {round(a['altitude_ft'] / 100):03d}"
        if a["target_altitude_ft"] != a["altitude_ft"]:
            label += (" climb " if a["target_altitude_ft"] > a["altitude_ft"] else " desc ") + \
                      f"{round(a['target_altitude_ft'] / 100):03d}"
        rows.append({"x": a["x_nm"], "y": a["y_nm"], "label": label, "phase": a["phase"],
                     "type": a["type"], "speed": a["speed_kt"], "emergency": "7700/7600" if emerg else "",
                     "squawk": a["squawk"]})
        vecs.append({"x": a["x_nm"], "y": a["y_nm"], "x2": x2, "y2": y2, "phase": a["phase"]})
    df, dv = pd.DataFrame(rows), pd.DataFrame(vecs)
    rings = pd.DataFrame([{"x": r * math.sin(math.radians(d)), "y": r * math.cos(math.radians(d)), "r": r, "d": d}
                          for r in (10, 20, 30, 40) for d in range(0, 361, 6)])
    ext = 50
    xs = alt.Scale(domain=[-ext, ext]); ys = alt.Scale(domain=[-ext, ext])
    ring = alt.Chart(rings).mark_line(color="#cfcfcf", strokeWidth=0.7).encode(
        x=alt.X("x:Q", scale=xs, title="nm east"), y=alt.Y("y:Q", scale=ys, title="nm north"),
        detail="r:N", order="d:Q")
    apt = alt.Chart(pd.DataFrame([{"x": 0, "y": 0}])).mark_point(shape="square", size=80, color="#444", filled=True
                                                               ).encode(x="x:Q", y="y:Q")
    vec = alt.Chart(dv).mark_rule(strokeWidth=1.6).encode(
        x="x:Q", y="y:Q", x2="x2:Q", y2="y2:Q", color=alt.Color("phase:N", scale=PHASE_COLOR, legend=None))
    pts = alt.Chart(df).mark_point(filled=True, size=90).encode(
        x="x:Q", y="y:Q", color=alt.Color("phase:N", scale=PHASE_COLOR, title="Phase"),
        tooltip=["label", "type", "phase", "speed", "squawk"])
    emerg = alt.Chart(df[df["emergency"] != ""]).mark_point(size=420, color="#c0392b", strokeWidth=2).encode(
        x="x:Q", y="y:Q")
    txt = alt.Chart(df).mark_text(align="left", dx=7, dy=-7, fontSize=11, color="#8a8f98", fontWeight="bold"
                                  ).encode(x="x:Q", y="y:Q", text="label")
    return (ring + apt + vec + pts + emerg + txt).properties(
        title=title, width="container", height=420)


st.set_page_config(page_title="Air Traffic Management Agent", page_icon="✈️", layout="wide")
st.title("✈️ Air Traffic Management Agent")
st.caption("AI decision support for air traffic coordination: training and simulation only. "
           "A licensed controller issues every clearance.")

tab_plan, tab_log = st.tabs(["Sector analysis", "Clearance and coordination log"])

with tab_plan:
    left, right = st.columns([1, 1], gap="large")
    with left:
        st.subheader("Sector snapshot")
        choice = st.selectbox("Load a sample scenario", list(SAMPLE_FILES))
        fname = SAMPLE_FILES[choice]
        scenario_text = st.text_area("Scenario JSON (editable)",
                                     value=(SAMPLES / fname).read_text(encoding="utf-8"), height=220,
                                     key=f"json_{fname}")
        try:
            scenario = json.loads(scenario_text)
            st.altair_chart(radar(scenario["aircraft"], "Current traffic (lines = 3-minute projection)"),
                            use_container_width=True)
        except (json.JSONDecodeError, KeyError) as e:
            scenario = None
            st.error(f"Scenario JSON is invalid: {e}")
        request = st.text_area("Controller request (optional)", value=SAMPLE_REQUESTS[fname], height=80,
                               key=f"req_{fname}")
        effort = st.select_slider("Analysis depth (effort)", ["low", "medium", "high", "xhigh"], value="high")
        go = st.button("🛰️ Analyse sector", type="primary", use_container_width=True, disabled=scenario is None)

    with right:
        st.subheader("Coordination plan")
        if go and scenario:
            box = st.status("Agent working…", expanded=True)

            def on_event(evt: dict) -> None:
                if evt["type"] == "tool_call":
                    box.write(f"🔧 `{evt['name']}` — {json.dumps(evt['input'])[:160]}")
                elif evt["type"] == "thinking":
                    box.caption("💭 " + evt["text"][:300])

            res = run_agent(scenario, request, effort, on_event=on_event)
            box.update(label=f"Done — {res.run_id}", state="error" if res.error else "complete", expanded=False)
            if res.error:
                st.error(res.error)

            p = res.plan
            if p:
                color = STATUS_STYLE.get(p["traffic_status"], "#555")
                st.markdown(
                    f"<div style='background:{color};color:white;padding:14px 18px;border-radius:10px;"
                    f"font-size:1.2rem;font-weight:600'>{p['traffic_status']} — {p['headline']}</div>",
                    unsafe_allow_html=True)
                c1, c2, c3, c4 = st.columns(4)
                c1.metric("Runway", p["runway_in_use"])
                c2.metric("Conflicts", len(p["conflicts"]))
                c3.metric("Verified clearances", len(res.verified_clearances))
                c4.metric("Arrivals", len(p["arrival_sequence"]))

                if p["conflicts"]:
                    st.markdown("**Conflicts**")
                    st.dataframe(p["conflicts"], use_container_width=True, hide_index=True)
                st.markdown("**Advisories (in priority order)**")
                for adv in sorted(p["advisories"], key=lambda a: a["priority"]):
                    verified = any(c["callsign"] == adv["callsign"].upper() for c in res.verified_clearances)
                    badge = "✅ verified by simulation" if verified else "ℹ️ advisory"
                    st.markdown(f"**{adv['priority']}. {adv['callsign']}: {adv['instruction']}** · {badge}  \n"
                                f"🎙️ _“{adv['phraseology']}”_  \n{adv['reason']}")
                if p["arrival_sequence"]:
                    st.markdown("**Arrival sequence**")
                    st.dataframe(p["arrival_sequence"], use_container_width=True, hide_index=True)
                if p["coordination"]:
                    st.markdown("**Coordination with other units**")
                    for c in p["coordination"]:
                        st.markdown(f"- {c}")
                if p["notes"]:
                    st.info(p["notes"])
                st.altair_chart(radar(res.final_traffic, "Traffic after the verified clearances"),
                                use_container_width=True)
            if res.summary:
                st.markdown("**Agent summary**")
                st.write(res.summary)
            with st.expander("Raw plan JSON / usage"):
                st.json({"run_id": res.run_id, "plan": p, "verified_clearances": res.verified_clearances,
                         "stop_reason": res.stop_reason, "usage": res.usage})
        else:
            st.write("Pick or edit a scenario, add a request if you like, then press **Analyse sector**.")

with tab_log:
    log = read_log()
    if log:
        st.dataframe(log, use_container_width=True, hide_index=True)
    else:
        st.write("No clearances or coordination messages logged yet.")
