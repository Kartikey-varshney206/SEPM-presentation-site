"""Air Traffic Management Agent (Claude Opus 5.5 + tool runner).

Given a traffic snapshot (aircraft positions, levels, speeds), runway and weather
information and an optional request from the controller, the agent:
  * predicts conflicts (losses of separation),
  * checks runway wind and wake-turbulence spacing,
  * builds an arrival sequence,
  * proposes clearances and VERIFIES each one by simulation before recommending it,
  * drafts coordination messages to adjacent units,
  * submits a structured coordination plan.

Decision SUPPORT for training and simulation only. A licensed controller issues
every clearance. Not for operational use.
"""

from __future__ import annotations

import copy
import json
import math
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Literal

import anthropic
from anthropic import beta_tool
from pydantic import BaseModel, ConfigDict, Field

import atc_sim
from atc_data import AIRCRAFT_PERFORMANCE, PRIORITY_RULES, SQUAWK_CODES

MODEL = "claude-opus-5-5"
LOG_FILE = Path(__file__).parent / "coordination_log.jsonl"

SYSTEM_PROMPT = f"""You are an air traffic management assistant supporting a licensed air traffic controller
in a training / simulation environment. You receive a traffic snapshot for one sector around an airport and
help the controller keep aircraft safely separated, sequence arrivals and coordinate with other units.

How to work:
1. Call get_traffic_picture, detect_conflicts and check_runway_wind first.
2. Handle problems in priority order:
{PRIORITY_RULES}
3. For every conflict, choose a resolution (usually an altitude change, otherwise a heading or speed change) and
   call propose_clearance. Only recommend clearances that propose_clearance reports as VERIFIED. If one is
   rejected, try another. Prefer the smallest change that works, and move the aircraft whose change is easiest
   (e.g. one already climbing/descending, or the non-emergency aircraft).
4. If there are arrivals, call compute_arrival_sequence and use speed control or vectoring to absorb delay.
5. Use draft_coordination for each handoff or message to another unit (Approach, Tower, adjacent sector).
6. Finish by calling submit_coordination_plan exactly once, then give the controller a two-sentence summary.

Rules:
- Use standard ICAO radiotelephony phraseology in the phraseology field, e.g.
  "SKY214, climb flight level 360, traffic converging from your left".
- Flight levels above the transition altitude (assume 6,000 ft): FL350 = 35,000 ft.
- Never recommend a clearance into a closed runway or one the wind check marks UNUSABLE.
- An aircraft squawking 7700/7600/7500 gets priority; see these meanings: {json.dumps(SQUAWK_CODES)}.
- You advise; the controller decides and transmits. Say clearly when the picture is uncertain.
"""


# ---------------------------------------------------------------------------
# Structured plan schema
# ---------------------------------------------------------------------------

class ConflictItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pair: str = Field(description="e.g. 'SKY214 / NRD88'")
    severity: Literal["IMMINENT", "PREDICTED"]
    time_to_loss_of_separation_s: int
    resolution: str = Field(description="Which clearance resolves it, or 'unresolved'")


class Advisory(BaseModel):
    model_config = ConfigDict(extra="forbid")
    priority: int = Field(description="1 = act first")
    callsign: str
    instruction: str = Field(description="Plain summary, e.g. 'Climb to FL360'")
    phraseology: str = Field(description="What the controller would say on frequency")
    reason: str


class SequenceItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    callsign: str
    landing_slot_min: float
    delay_min: float
    absorption: str


class CoordinationPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    traffic_status: Literal["NORMAL", "BUSY", "CONFLICT", "EMERGENCY"]
    headline: str
    runway_in_use: str
    conflicts: list[ConflictItem]
    advisories: list[Advisory]
    arrival_sequence: list[SequenceItem]
    coordination: list[str] = Field(description="Messages to other units, one per item")
    notes: str


# ---------------------------------------------------------------------------
# Run state and result
# ---------------------------------------------------------------------------

@dataclass
class PlanResult:
    run_id: str
    plan: dict | None = None
    summary: str = ""
    verified_clearances: list[dict] = field(default_factory=list)
    coordination_messages: list[dict] = field(default_factory=list)
    final_traffic: list[dict] = field(default_factory=list)
    trace: list[dict] = field(default_factory=list)
    stop_reason: str | None = None
    usage: dict = field(default_factory=dict)
    error: str | None = None


def _log(record: dict) -> None:
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


def build_tools(scenario: dict, result: PlanResult) -> list:
    # Working copy: verified clearances are applied here, so later checks see them.
    traffic = [atc_sim.normalize(a) for a in copy.deepcopy(scenario["aircraft"])]
    result.final_traffic = traffic

    def find(callsign: str) -> int:
        cs = callsign.upper().strip()
        for i, a in enumerate(traffic):
            if a["callsign"] == cs:
                return i
        raise KeyError(cs)

    @beta_tool
    def get_traffic_picture() -> str:
        """Get every aircraft in the sector with position, level, speed, phase, squawk and wake category,
        including any clearances already verified in this session."""
        rows = []
        for a in traffic:
            p = atc_sim.perf(a["type"])
            rows.append({
                **{k: a[k] for k in ("callsign", "type", "phase", "squawk", "heading", "speed_kt",
                                     "altitude_ft", "target_altitude_ft")},
                "position_nm": [round(a["x_nm"], 1), round(a["y_nm"], 1)],
                "distance_to_airport_nm": round(math.hypot(a["x_nm"], a["y_nm"]), 1),
                "wake": p["wake"],
                "squawk_meaning": SQUAWK_CODES.get(a["squawk"], "normal"),
                "remarks": a.get("remarks", ""),
            })
        return json.dumps({"airport": scenario.get("airport"), "aircraft": rows})

    @beta_tool
    def detect_conflicts(lookahead_minutes: float = 10) -> str:
        """Predict losses of separation (horizontal and vertical) within the look-ahead window,
        using the current traffic with any verified clearances applied.

        Args:
            lookahead_minutes: How far ahead to predict, 1-20 minutes.
        """
        mins = max(1, min(20, lookahead_minutes))
        conflicts = atc_sim.detect_conflicts(traffic, mins)
        return json.dumps({"lookahead_minutes": mins, "conflict_count": len(conflicts), "conflicts": conflicts})

    @beta_tool
    def get_aircraft_performance(aircraft_type: str) -> str:
        """Typical performance and wake category for an ICAO aircraft type designator.

        Args:
            aircraft_type: ICAO type, e.g. B738, A388.
        """
        p = AIRCRAFT_PERFORMANCE.get(aircraft_type.upper())
        return json.dumps(p or {"error": f"Unknown type. Known: {sorted(AIRCRAFT_PERFORMANCE)}"})

    @beta_tool
    def check_runway_wind() -> str:
        """Headwind / crosswind / tailwind for every runway with the current weather, best runway first."""
        return json.dumps({
            "weather": scenario.get("weather", {}),
            "runways": atc_sim.runway_wind(scenario.get("runways", []), scenario.get("weather", {})),
        })

    @beta_tool
    def check_wake_separation(leader_callsign: str, follower_callsign: str) -> str:
        """Required wake-turbulence spacing on final between two aircraft, and their current distance.

        Args:
            leader_callsign: The aircraft landing first.
            follower_callsign: The aircraft behind it.
        """
        try:
            a, b = traffic[find(leader_callsign)], traffic[find(follower_callsign)]
        except KeyError as e:
            return json.dumps({"error": f"Unknown callsign {e}"})
        w = atc_sim.wake_separation_nm(a["type"], b["type"])
        w["current_distance_nm"] = round(math.hypot(a["x_nm"] - b["x_nm"], a["y_nm"] - b["y_nm"]), 1)
        return json.dumps(w)

    @beta_tool
    def compute_arrival_sequence() -> str:
        """Arrival sequence for the runway in use: emergencies first, then by ETA, spaced for wake
        turbulence, with each aircraft's delay and a suggested way to absorb it."""
        return json.dumps(atc_sim.arrival_sequence(traffic))

    @beta_tool
    def propose_clearance(callsign: str, kind: str, value: float, phraseology: str, reason: str) -> str:
        """Simulate a clearance. If it creates no new conflict for that aircraft over the next 10 minutes,
        it is VERIFIED and applied to the working traffic picture; otherwise it is REJECTED and nothing changes.

        Args:
            callsign: Aircraft to instruct.
            kind: One of "altitude" (value in feet, e.g. 36000), "heading" (degrees), "speed" (knots), "hold" (value ignored).
            value: The new altitude in feet, heading in degrees, or speed in knots.
            phraseology: The radio instruction the controller would transmit.
            reason: Why this clearance is needed.
        """
        try:
            idx = find(callsign)
        except KeyError:
            return json.dumps({"status": "REJECTED", "why": f"Unknown callsign {callsign}"})
        before = atc_sim.detect_conflicts(traffic, 10, only=traffic[idx]["callsign"])
        try:
            changed = atc_sim.apply_instruction(traffic[idx], kind, value)
        except ValueError as e:
            return json.dumps({"status": "REJECTED", "why": str(e)})
        trial = traffic[:idx] + [changed] + traffic[idx + 1:]
        after = atc_sim.detect_conflicts(trial, 10, only=changed["callsign"])
        if after:
            return json.dumps({
                "status": "REJECTED",
                "why": "This clearance still leaves (or creates) a loss of separation.",
                "conflicts_after": after,
            })
        traffic[idx] = changed
        record = {
            "clearance_id": f"CLR-{uuid.uuid4().hex[:6].upper()}",
            "run_id": result.run_id,
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "callsign": changed["callsign"], "kind": kind, "value": value,
            "phraseology": phraseology, "reason": reason,
            "conflicts_resolved": [c["pair"] for c in before],
            "status": "VERIFIED - awaiting controller",
        }
        result.verified_clearances.append(record)
        _log({"type": "clearance", **record})
        return json.dumps({"status": "VERIFIED", "clearance_id": record["clearance_id"],
                           "conflicts_resolved": record["conflicts_resolved"]})

    @beta_tool
    def draft_coordination(to_unit: str, message: str) -> str:
        """Draft a coordination message or handoff to another ATC unit (it is logged, not sent).

        Args:
            to_unit: e.g. "Approach", "Tower", "Sector North", "Airport operations".
            message: The coordination text.
        """
        rec = {"type": "coordination", "run_id": result.run_id, "to_unit": to_unit, "message": message,
               "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        result.coordination_messages.append(rec)
        _log(rec)
        return json.dumps({"drafted": True})

    @beta_tool(input_schema=CoordinationPlan, strict=True)
    def submit_coordination_plan(**plan) -> str:
        """Submit the final structured coordination plan for the controller. Call exactly once, at the end."""
        result.plan = CoordinationPlan.model_validate(plan).model_dump()
        return "Plan received."

    return [get_traffic_picture, detect_conflicts, get_aircraft_performance, check_runway_wind,
            check_wake_separation, compute_arrival_sequence, propose_clearance, draft_coordination,
            submit_coordination_plan]


# ---------------------------------------------------------------------------
# Running the agent
# ---------------------------------------------------------------------------

def run_agent(
    scenario: dict,
    controller_request: str = "",
    effort: str = "high",
    on_event: Callable[[dict], None] | None = None,
    client: anthropic.Anthropic | None = None,
) -> PlanResult:
    result = PlanResult(run_id=f"ATM-{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:4]}")
    not_signed_in = "Not authenticated. Run `ant auth login` or set ANTHROPIC_API_KEY, then restart the app."

    def emit(evt: dict) -> None:
        result.trace.append(evt)
        if on_event:
            on_event(evt)

    try:
        client = client or anthropic.Anthropic()
    except TypeError:  # no API key, token or sign-in profile found
        result.error = not_signed_in
        return result

    user_text = (
        "<sector_snapshot>\n" + json.dumps(scenario, indent=1) + "\n</sector_snapshot>\n\n"
        + (f"<controller_request>\n{controller_request.strip()}\n</controller_request>\n\n"
           if controller_request.strip() else "")
        + "Analyse this sector and produce a coordination plan."
    )

    try:
        runner = client.beta.messages.tool_runner(
            model=MODEL,
            max_tokens=16000,
            system=SYSTEM_PROMPT,
            tools=build_tools(scenario, result),
            thinking={"type": "adaptive", "display": "summarized"},
            output_config={"effort": effort},
            # If a safety classifier declines, the API re-runs on a fallback model automatically.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            max_iterations=25,
            messages=[{"role": "user", "content": user_text}],
        )
        totals = {"input_tokens": 0, "output_tokens": 0}
        last = None
        for message in runner:
            last = message
            totals["input_tokens"] += message.usage.input_tokens or 0
            totals["output_tokens"] += message.usage.output_tokens or 0
            for block in message.content:
                if block.type == "thinking" and block.thinking:
                    emit({"type": "thinking", "text": block.thinking})
                elif block.type == "text" and block.text.strip():
                    emit({"type": "text", "text": block.text})
                elif block.type == "tool_use":
                    emit({"type": "tool_call", "name": block.name, "input": block.input})
        result.usage = totals
        if last is not None:
            result.stop_reason = last.stop_reason
            if last.stop_reason == "refusal":
                result.error = "The model declined this request (refusal)."
            result.summary = "\n".join(b.text for b in last.content if b.type == "text").strip()
        if result.plan is None and not result.error:
            result.error = "The agent finished without submitting a coordination plan."
    except anthropic.AuthenticationError:
        result.error = not_signed_in
    except TypeError as e:
        if "authentication" not in str(e).lower():
            raise
        result.error = not_signed_in
    except anthropic.RateLimitError:
        result.error = "Rate limited even after retries. Try again shortly."
    except anthropic.BadRequestError as e:
        result.error = f"Bad request: {e.message}"
    except anthropic.APIStatusError as e:
        result.error = f"API error {e.status_code}: {e.message}"
    except anthropic.APIConnectionError:
        result.error = "Network error: could not reach the Claude API."
    return result


def read_log(limit: int = 200) -> list[dict]:
    if not LOG_FILE.exists():
        return []
    lines = LOG_FILE.read_text(encoding="utf-8").splitlines()
    return [json.loads(l) for l in reversed(lines[-limit:]) if l.strip()]


# ---------------------------------------------------------------------------
# CLI:  python atc_agent.py samples/converging_traffic.json --request "..."
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description="Air traffic management agent")
    p.add_argument("scenario", type=Path, help="Scenario JSON file")
    p.add_argument("--request", default="", help="Optional request from the controller")
    p.add_argument("--effort", default="high", choices=["low", "medium", "high", "xhigh", "max"])
    a = p.parse_args()

    def show(evt: dict) -> None:
        if evt["type"] == "tool_call":
            print(f"  -> {evt['name']}({json.dumps(evt['input'])[:140]})")

    res = run_agent(json.loads(a.scenario.read_text(encoding="utf-8")), a.request, a.effort, on_event=show)
    print()
    if res.error:
        print("ERROR:", res.error)
    if res.plan:
        print(json.dumps(res.plan, indent=2))
    print("\nSummary:", res.summary)
    print("Verified clearances:", [c["clearance_id"] for c in res.verified_clearances], "| tokens:", res.usage)
