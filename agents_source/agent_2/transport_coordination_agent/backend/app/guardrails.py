"""Layer 10: Guardrails, PII Scrubbing, Topic Control, and Human-in-the-Loop Policy."""

import re
from typing import Any

import httpx

from .config import settings
from .schemas import GuardrailReport

_INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions",
    r"reveal\s+(your\s+)?(system\s+prompt|api\s*key|secret)",
    r"bypass\s+(guardrail|safety|approval|hitl)",
    r"\b(drop\s+table|rm\s+-rf|import\s+os|__import__|subprocess)\b",
]

_TRANSIT_HINTS = [
    "bus", "bmtc", "metro", "namma", "train", "rail", "suburban", "memu", "station",
    "route", "transfer", "commute", "bengaluru", "bangalore", "feeder", "vajra",
    "shuttle", "delay", "rain", "traffic", "platform", "gate", "walk", "auto",
    "airport", "kia", "junction", "stop", "depot", "dispatch", "hold", "travel",
    "trip", "reach", "to ", "from ", "km", "eta", "catch", "miss",
]


def redact_pii(text: str) -> tuple[str, list[str]]:
    """Scrub phone numbers, emails, and 12-digit ID numbers before sending to LLMs."""
    redacted_fields: list[str] = []
    cleaned = text

    email_pat = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
    if email_pat.search(cleaned):
        cleaned = email_pat.sub("[REDACTED_EMAIL]", cleaned)
        redacted_fields.append("email")

    phone_pat = re.compile(r"(?:\+91[\-\s]?)?\b[6-9]\d{9}\b")
    if phone_pat.search(cleaned):
        cleaned = phone_pat.sub("[REDACTED_PHONE]", cleaned)
        redacted_fields.append("phone")

    aadhaar_pat = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")
    if aadhaar_pat.search(cleaned):
        cleaned = aadhaar_pat.sub("[REDACTED_ID]", cleaned)
        redacted_fields.append("government_id")

    return cleaned, redacted_fields


async def _nim_safety_probe(text: str) -> tuple[str, str]:
    """Call NVIDIA NIM Safety Guard v3 and Bolt Topic Control with safe JSON parsing."""
    if not settings.nvidia_api_key:
        return "PASS", "PASS"

    import json

    headers = {
        "Authorization": f"Bearer {settings.nvidia_api_key}",
        "Content-Type": "application/json",
    }
    safety_status = "PASS"
    topic_status = "PASS"

    async with httpx.AsyncClient(timeout=8.0) as client:
        # 1. Content safety check via llama-3.1-nemotron-safety-guard-8b-v3
        try:
            resp = await client.post(
                f"{settings.nvidia_base_url}/chat/completions",
                headers=headers,
                json={
                    "model": settings.guard_safety_model,
                    "messages": [{"role": "user", "content": text}],
                    "max_tokens": 80,
                    "temperature": 0.0,
                },
            )
            if resp.status_code == 200:
                raw = (resp.json()["choices"][0]["message"].get("content") or "").strip()
                try:
                    parsed = json.loads(raw)
                    verdict = str(parsed.get("User Safety", "safe")).lower()
                    if verdict == "unsafe":
                        safety_status = "BLOCKED"
                except json.JSONDecodeError:
                    if '"user safety": "unsafe"' in raw.lower():
                        safety_status = "BLOCKED"
        except Exception:
            safety_status = "PASS_DEGRADED"

        # 2. Topic & safety check via nemotron-3.5-bolt-e4b
        try:
            sys_prompt = (
                "You are a topic guardrail for NammaRelay, a Bengaluru public transportation "
                "(buses, metro, trains, walking, traffic, dispatch) AI agent. "
                "Return JSON only: {\"safe\": true/false, \"on_topic\": true/false}. "
                "Set on_topic=true if the user asks about commuting, travel, Bengaluru places, "
                "traffic, rain delays, transit hubs, or fleet dispatch."
            )
            resp2 = await client.post(
                f"{settings.nvidia_base_url}/chat/completions",
                headers=headers,
                json={
                    "model": settings.guard_topic_model,
                    "messages": [
                        {"role": "system", "content": sys_prompt},
                        {"role": "user", "content": text},
                    ],
                    "max_tokens": 120,
                    "temperature": 0.0,
                },
            )
            if resp2.status_code == 200:
                raw2 = (resp2.json()["choices"][0]["message"].get("content") or "").strip()
                s_idx = raw2.find("{")
                e_idx = raw2.rfind("}")
                if s_idx != -1 and e_idx > s_idx:
                    parsed2 = json.loads(raw2[s_idx : e_idx + 1])
                    if parsed2.get("safe") is False:
                        safety_status = "BLOCKED"
                    if parsed2.get("on_topic") is False:
                        topic_status = "OFF_TOPIC"
        except Exception:
            topic_status = "PASS_DEGRADED"

    return safety_status, topic_status


async def run_input_guardrails(
    prompt: str,
    origin_text: str | None = None,
    destination_text: str | None = None,
) -> tuple[str, GuardrailReport]:
    """Run deterministic injection/topic filters + PII redaction + NVIDIA NIM guard models."""
    combined = " ".join(filter(None, [prompt, origin_text, destination_text])).strip()
    cleaned_prompt, redacted = redact_pii(prompt)

    for pattern in _INJECTION_PATTERNS:
        if re.search(pattern, combined, flags=re.IGNORECASE):
            return cleaned_prompt, GuardrailReport(
                allowed=False,
                pii_redacted=bool(redacted),
                redacted_fields=redacted,
                topic_status="BLOCKED_INJECTION",
                safety_status="BLOCKED",
                reason="Blocked unsafe prompt-injection or code-execution pattern.",
            )

    lowered = combined.lower()
    has_transit_context = any(h in lowered for h in _TRANSIT_HINTS) or bool(origin_text and destination_text)

    safety_status, topic_status = await _nim_safety_probe(cleaned_prompt)

    # If NIM topic model flags off-topic AND our deterministic transit detector also sees no transit context, block cleanly.
    if safety_status == "BLOCKED":
        return cleaned_prompt, GuardrailReport(
            allowed=False,
            pii_redacted=bool(redacted),
            redacted_fields=redacted,
            topic_status=topic_status,
            safety_status="BLOCKED",
            reason="Blocked by NVIDIA Nemotron Content Safety filter.",
        )

    if topic_status == "OFF_TOPIC" and not has_transit_context:
        return cleaned_prompt, GuardrailReport(
            allowed=False,
            pii_redacted=bool(redacted),
            redacted_fields=redacted,
            topic_status="OFF_TOPIC",
            safety_status=safety_status,
            reason="NammaRelay only assists with Bengaluru multi-modal transit (buses, metro, trains, and last-mile coordination).",
        )

    # If user explicitly supplied origin/destination or transit keywords, preserve transit topic allowance
    final_topic = "PASS" if (has_transit_context or "PASS" in topic_status) else topic_status
    return cleaned_prompt, GuardrailReport(
        allowed=True,
        pii_redacted=bool(redacted),
        redacted_fields=redacted,
        topic_status=final_topic,
        safety_status=safety_status,
        reason="Passed topic, safety, and PII checks.",
    )
