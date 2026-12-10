"""Airport Security Threat-Screening Agent (Claude Opus 5.5 + tool runner).

The agent looks at any combination of:
  * a baggage X-ray / scanner image,
  * a written incident or officer report,
  * a bag item manifest (one item per line),
then consults the rulebook tools, logs alerts, and submits a structured threat report.

It is a decision-SUPPORT tool: a trained human officer makes every final call.
"""

from __future__ import annotations

import base64
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Literal

import anthropic
from anthropic import beta_tool
from pydantic import BaseModel, ConfigDict, Field

from threat_db import (
    BEHAVIOR_INDICATORS,
    ESCALATION_PROTOCOLS,
    PROHIBITED_ITEMS,
    SEVERITY_ORDER,
)

MODEL = "claude-opus-5-5"
ALERT_LOG = Path(__file__).parent / "alerts.jsonl"

SYSTEM_PROMPT = """You are an aviation-security screening assistant supporting trained checkpoint officers.
You review baggage scanner images, written incident reports, and bag item manifests, and you identify potential
security threats and prohibited items.

How to work:
1. Look at every input you were given. For an image, describe what you can actually see (shapes, densities,
   organic/inorganic colour coding if present) before naming items. Say when an object is obscured or ambiguous.
2. For every item of interest, call lookup_item_rules. For liquids or lithium batteries with a stated size, also
   call check_quantity_limits. For incident reports, call assess_behavior_indicators.
3. Decide one overall threat level: CLEAR, LOW, MEDIUM, HIGH or CRITICAL. Call get_escalation_protocol for it.
4. If the level is MEDIUM or above, call log_alert once.
5. Finish by calling submit_threat_report exactly once. Then reply with a two-sentence summary for the officer.

Rules you must follow:
- Assess items and observable behaviour only. Never use or infer race, ethnicity, nationality, religion, gender,
  religious dress, accent, or appearance as a risk factor. If a report contains such details, ignore them for scoring
  and say so in the report's notes.
- Nervousness alone is not an indicator.
- When an image is unclear, recommend a physical search rather than guessing. Never mark something CLEAR just
  because you could not see it.
- Prefer the higher level when two levels are plausible for a potential weapon or explosive; prefer the lower
  level for routine rule violations (e.g. an oversized shampoo).
- You advise; the officer decides. Do not tell anyone to use force.
"""


# ---------------------------------------------------------------------------
# Structured report schema (used as the submit_threat_report tool input)
# ---------------------------------------------------------------------------

ThreatLevel = Literal["CLEAR", "LOW", "MEDIUM", "HIGH", "CRITICAL"]


class Finding(BaseModel):
    model_config = ConfigDict(extra="forbid")
    item: str = Field(description="What was found, e.g. 'folding knife, ~9 cm blade'")
    source: Literal["image", "incident_report", "manifest"]
    severity: Literal["NONE", "LOW", "MEDIUM", "HIGH", "CRITICAL"]
    confidence: Literal["low", "medium", "high"]
    location: str = Field(description="Where in the bag / image, or 'n/a'")
    rule: str = Field(description="The rule that applies, from lookup_item_rules")
    recommended_action: str


class ThreatReport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    threat_level: ThreatLevel
    headline: str = Field(description="One line for the officer's screen")
    findings: list[Finding]
    recommended_actions: list[str] = Field(description="Ordered steps for the officer")
    notify: list[str] = Field(description="Who must be notified; empty if nobody")
    requires_physical_search: bool
    notes: str = Field(description="Caveats, ambiguities, anything ignored for fairness")


# ---------------------------------------------------------------------------
# Run result
# ---------------------------------------------------------------------------

@dataclass
class ScreeningResult:
    screening_id: str
    report: dict | None = None
    summary: str = ""
    trace: list[dict] = field(default_factory=list)
    alert_ids: list[str] = field(default_factory=list)
    stop_reason: str | None = None
    usage: dict = field(default_factory=dict)
    error: str | None = None


# ---------------------------------------------------------------------------
# Tools (built per run so each screening captures its own report and alerts)
# ---------------------------------------------------------------------------

def _match_items(query: str) -> list[tuple[str, dict]]:
    q = query.lower()
    hits = []
    for key, rule in PROHIBITED_ITEMS.items():
        if key.replace("_", " ") in q or any(alias in q for alias in rule["aliases"]):
            hits.append((key, rule))
    # Most severe first so the model sees the worst case.
    hits.sort(key=lambda kv: SEVERITY_ORDER.index(kv[1]["severity"]), reverse=True)
    return hits


def build_tools(result: ScreeningResult) -> list:
    @beta_tool
    def lookup_item_rules(item_description: str) -> str:
        """Look up carry-on / checked-baggage rules, severity and required action for an item.

        Args:
            item_description: Plain description of the item, e.g. "folding pocket knife" or "500 ml water bottle".
        """
        hits = _match_items(item_description)
        if not hits:
            return json.dumps({
                "match": None,
                "message": "No rule matched. Treat as unknown: describe it, and if it could be a weapon, "
                           "explosive or chemical, recommend a physical search.",
            })
        return json.dumps([
            {"rule_id": k, **{f: v for f, v in r.items() if f != "aliases"}} for k, r in hits
        ])

    @beta_tool
    def check_quantity_limits(kind: str, amount: float, unit: str) -> str:
        """Check a liquid volume or lithium-battery rating against carry-on limits.

        Args:
            kind: Either "liquid" or "lithium_battery".
            amount: The numeric amount.
            unit: For liquids "ml", "l" or "oz". For batteries "Wh", or "mAh" (assumes 3.7 V).
        """
        kind, unit = kind.lower().strip(), unit.lower().strip()
        if kind == "liquid":
            ml = amount * {"ml": 1, "l": 1000, "oz": 29.5735}.get(unit, 1)
            ok = ml <= 100
            return json.dumps({
                "volume_ml": round(ml, 1),
                "carry_on_allowed": ok,
                "verdict": "Within 100 ml limit" if ok else "Over 100 ml: discard, or move to checked baggage",
                "severity": "NONE" if ok else "LOW",
            })
        if kind == "lithium_battery":
            wh = amount if unit == "wh" else amount * 3.7 / 1000
            if wh <= 100:
                verdict, sev = "Carry-on allowed; spares prohibited in checked baggage", "NONE"
            elif wh <= 160:
                verdict, sev = "Carry-on only with airline approval, max 2 spares", "LOW"
            else:
                verdict, sev = "Prohibited on passenger aircraft (>160 Wh)", "MEDIUM"
            return json.dumps({"watt_hours": round(wh, 1), "verdict": verdict, "severity": sev})
        return json.dumps({"error": "kind must be 'liquid' or 'lithium_battery'"})

    @beta_tool
    def assess_behavior_indicators(observed_behaviors: list[str]) -> str:
        """Score observed passenger behaviours against the behaviour-indicator list.

        Behaviour only: never pass race, religion, nationality, appearance, accent or similar.

        Args:
            observed_behaviors: Short phrases, e.g. ["left bag unattended", "refused bag search"].
        """
        out = []
        for b in observed_behaviors:
            bl = b.lower()
            match = next(
                ((k, v) for k, v in BEHAVIOR_INDICATORS.items()
                 if any(w in bl for w in k.split() if len(w) > 4)),
                None,
            )
            out.append({
                "observed": b,
                "closest_indicator": match[0] if match else None,
                "weight": match[1] if match else "UNLISTED (use judgement; behaviour only)",
            })
        return json.dumps({"indicators": out, "reference_list": BEHAVIOR_INDICATORS})

    @beta_tool
    def get_escalation_protocol(threat_level: str) -> str:
        """Get the standard operating procedure for a threat level.

        Args:
            threat_level: One of CLEAR, LOW, MEDIUM, HIGH, CRITICAL.
        """
        proto = ESCALATION_PROTOCOLS.get(threat_level.upper())
        if proto is None:
            return json.dumps({"error": f"Unknown level. Use one of {list(ESCALATION_PROTOCOLS)}"})
        return json.dumps({"threat_level": threat_level.upper(), **proto})

    @beta_tool
    def log_alert(threat_level: str, summary: str, items: list[str]) -> str:
        """Record a security alert in the checkpoint alert log. Use once, for MEDIUM or above.

        Args:
            threat_level: MEDIUM, HIGH or CRITICAL.
            summary: One-sentence description of the alert.
            items: The items or behaviours that triggered it.
        """
        alert_id = f"ALT-{uuid.uuid4().hex[:8].upper()}"
        record = {
            "alert_id": alert_id,
            "screening_id": result.screening_id,
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "threat_level": threat_level.upper(),
            "summary": summary,
            "items": items,
            "status": "OPEN - awaiting officer review",
        }
        with ALERT_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
        result.alert_ids.append(alert_id)
        return json.dumps({"logged": True, "alert_id": alert_id})

    @beta_tool(input_schema=ThreatReport, strict=True)
    def submit_threat_report(**report) -> str:
        """Submit the final structured threat report for the officer. Call exactly once, at the end."""
        result.report = ThreatReport.model_validate(report).model_dump()
        return "Report received."

    return [
        lookup_item_rules,
        check_quantity_limits,
        assess_behavior_indicators,
        get_escalation_protocol,
        log_alert,
        submit_threat_report,
    ]


# ---------------------------------------------------------------------------
# Running a screening
# ---------------------------------------------------------------------------

def _image_block(image_bytes: bytes, media_type: str) -> dict:
    return {
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": media_type,
            "data": base64.standard_b64encode(image_bytes).decode("utf-8"),
        },
    }


def build_user_content(
    image: tuple[bytes, str] | None,
    incident_report: str | None,
    manifest: str | None,
) -> list[dict]:
    content: list[dict] = []
    if image:
        content.append(_image_block(*image))
        content.append({"type": "text", "text": "Above: baggage scanner image for this screening."})
    if incident_report and incident_report.strip():
        content.append({"type": "text",
                        "text": f"<incident_report>\n{incident_report.strip()}\n</incident_report>"})
    if manifest and manifest.strip():
        content.append({"type": "text",
                        "text": f"<bag_manifest>\n{manifest.strip()}\n</bag_manifest>"})
    content.append({"type": "text",
                    "text": "Screen these inputs for security threats and submit your threat report."})
    return content


def run_screening(
    image: tuple[bytes, str] | None = None,
    incident_report: str | None = None,
    manifest: str | None = None,
    effort: str = "high",
    on_event: Callable[[dict], None] | None = None,
    client: anthropic.Anthropic | None = None,
) -> ScreeningResult:
    """Run one screening. `image` is (bytes, media_type), e.g. (data, "image/png")."""
    if not (image or (incident_report or "").strip() or (manifest or "").strip()):
        raise ValueError("Provide at least one input: an image, an incident report or a manifest.")

    result = ScreeningResult(screening_id=f"SCR-{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:4]}")
    not_signed_in = ("Not authenticated. Run `ant auth login` or set ANTHROPIC_API_KEY, "
                     "then restart the app.")
    try:
        client = client or anthropic.Anthropic()
    except TypeError:  # raised when no API key, token or sign-in profile is found
        result.error = not_signed_in
        return result

    def emit(evt: dict) -> None:
        result.trace.append(evt)
        if on_event:
            on_event(evt)

    try:
        runner = client.beta.messages.tool_runner(
            model=MODEL,
            max_tokens=16000,
            system=SYSTEM_PROMPT,
            tools=build_tools(result),
            thinking={"type": "adaptive", "display": "summarized"},
            output_config={"effort": effort},
            # If a safety classifier declines, the API re-runs on a fallback model automatically.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            max_iterations=15,
            messages=[{"role": "user",
                       "content": build_user_content(image, incident_report, manifest)}],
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
        if result.report is None and not result.error:
            result.error = "The agent finished without submitting a structured report."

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


def read_alerts(limit: int = 100) -> list[dict]:
    if not ALERT_LOG.exists():
        return []
    lines = ALERT_LOG.read_text(encoding="utf-8").splitlines()
    return [json.loads(l) for l in reversed(lines[-limit:]) if l.strip()]


# ---------------------------------------------------------------------------
# CLI:  python agent.py --manifest samples/manifest_suspicious.txt --image samples/xray_bag.png
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import argparse
    import mimetypes

    p = argparse.ArgumentParser(description="Airport security threat-screening agent")
    p.add_argument("--image", type=Path)
    p.add_argument("--report", type=Path, help="Incident report text file")
    p.add_argument("--manifest", type=Path, help="Bag manifest text file")
    p.add_argument("--effort", default="high", choices=["low", "medium", "high", "xhigh", "max"])
    a = p.parse_args()

    img = None
    if a.image:
        img = (a.image.read_bytes(), mimetypes.guess_type(a.image.name)[0] or "image/png")

    def show(evt: dict) -> None:
        if evt["type"] == "tool_call":
            print(f"  -> {evt['name']}({json.dumps(evt['input'])[:140]})")

    res = run_screening(
        image=img,
        incident_report=a.report.read_text(encoding="utf-8") if a.report else None,
        manifest=a.manifest.read_text(encoding="utf-8") if a.manifest else None,
        effort=a.effort,
        on_event=show,
    )
    print()
    if res.error:
        print("ERROR:", res.error)
    if res.report:
        print(json.dumps(res.report, indent=2))
    print("\nSummary:", res.summary)
    print("Alerts:", res.alert_ids, "| tokens:", res.usage)
