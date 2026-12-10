"""Streamlit UI for the airport security threat-screening agent.

Run:  streamlit run app.py
"""

from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from agent import run_screening, read_alerts

SAMPLES = Path(__file__).parent / "samples"

LEVEL_STYLE = {
    "CLEAR":    ("#1b7f3b", "✅"),
    "LOW":      ("#4a7ab8", "🔵"),
    "MEDIUM":   ("#c98a00", "🟠"),
    "HIGH":     ("#c0392b", "🔴"),
    "CRITICAL": ("#7b0000", "🚨"),
}

st.set_page_config(page_title="Security Screening Agent", page_icon="🛂", layout="wide")
st.title("🛂 Airport Security Screening Agent")
st.caption("AI decision support for checkpoint officers. Every final decision rests with a trained officer.")

tab_screen, tab_alerts = st.tabs(["New screening", "Alert log"])


def sample(name: str) -> str:
    p = SAMPLES / name
    return p.read_text(encoding="utf-8") if p.exists() else ""


with tab_screen:
    left, right = st.columns([1, 1], gap="large")

    with left:
        st.subheader("Inputs")
        preset = st.selectbox(
            "Load a sample case (optional)",
            ["— none —", "Suspicious bag (manifest + X-ray)", "Unattended bag incident", "Routine traveller"],
        )
        defaults = {
            "Suspicious bag (manifest + X-ray)": ("", sample("manifest_suspicious.txt"), "xray_bag.png"),
            "Unattended bag incident": (sample("incident_unattended_bag.txt"), "", None),
            "Routine traveller": ("", sample("manifest_routine.txt"), None),
        }.get(preset, ("", "", None))

        uploaded = st.file_uploader("Baggage scanner image", type=["png", "jpg", "jpeg", "webp", "gif"])
        image = None
        if uploaded is not None:
            image = (uploaded.getvalue(), uploaded.type or "image/png")
        elif defaults[2] and (SAMPLES / defaults[2]).exists():
            image = ((SAMPLES / defaults[2]).read_bytes(), "image/png")
        if image:
            st.image(image[0], caption="Scanner image", use_container_width=True)

        report_text = st.text_area("Incident / officer report", value=defaults[0], height=150,
                                   placeholder="What did the officer observe? Behaviour only.")
        manifest_text = st.text_area("Bag item manifest (one item per line)", value=defaults[1], height=150)
        effort = st.select_slider("Analysis depth (effort)", ["low", "medium", "high", "xhigh"], value="high")
        go = st.button("🔍 Screen for threats", type="primary", use_container_width=True)

    with right:
        st.subheader("Result")
        if go:
            if not (image or report_text.strip() or manifest_text.strip()):
                st.warning("Add at least one input.")
                st.stop()

            trace_box = st.status("Agent working…", expanded=True)

            def on_event(evt: dict) -> None:
                if evt["type"] == "tool_call":
                    trace_box.write(f"🔧 `{evt['name']}` — {json.dumps(evt['input'])[:160]}")
                elif evt["type"] == "thinking":
                    trace_box.caption("💭 " + evt["text"][:300])

            res = run_screening(image=image, incident_report=report_text,
                                manifest=manifest_text, effort=effort, on_event=on_event)
            trace_box.update(label=f"Done — {res.screening_id}",
                             state="error" if res.error else "complete", expanded=False)

            if res.error:
                st.error(res.error)

            r = res.report
            if r:
                color, icon = LEVEL_STYLE.get(r["threat_level"], ("#555", "❔"))
                st.markdown(
                    f"<div style='background:{color};color:white;padding:14px 18px;border-radius:10px;"
                    f"font-size:1.25rem;font-weight:600'>{icon} {r['threat_level']} — {r['headline']}</div>",
                    unsafe_allow_html=True,
                )
                c1, c2, c3 = st.columns(3)
                c1.metric("Findings", len(r["findings"]))
                c2.metric("Physical search", "Required" if r["requires_physical_search"] else "Not required")
                c3.metric("Alerts logged", len(res.alert_ids))

                if r["findings"]:
                    st.markdown("**Findings**")
                    st.dataframe(r["findings"], use_container_width=True, hide_index=True)

                st.markdown("**Recommended actions**")
                for i, step in enumerate(r["recommended_actions"], 1):
                    st.markdown(f"{i}. {step}")
                if r["notify"]:
                    st.markdown("**Notify:** " + ", ".join(r["notify"]))
                if r["notes"]:
                    st.info(r["notes"])

            if res.summary:
                st.markdown("**Agent summary**")
                st.write(res.summary)

            with st.expander("Raw report JSON / usage"):
                st.json({"screening_id": res.screening_id, "report": r, "alerts": res.alert_ids,
                         "stop_reason": res.stop_reason, "usage": res.usage})
        else:
            st.write("Add a scanner image, an incident report, and/or a manifest, then press **Screen for threats**.")

with tab_alerts:
    alerts = read_alerts()
    if not alerts:
        st.write("No alerts logged yet.")
    else:
        st.dataframe(alerts, use_container_width=True, hide_index=True)
