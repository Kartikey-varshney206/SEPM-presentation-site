"""Layer 2 & 3: NVIDIA NIM Brain & LiteLLM Multi-Model Gateway."""

import json
import re
import time
from typing import Any

import httpx
import litellm

from .config import settings

# Disable LiteLLM noisy telemetry/stdout clutter
litellm.telemetry = False
litellm.suppress_debug_info = True


class GatewayUsage:
    """Tracks token usage and latency across a single coordination run."""

    def __init__(self) -> None:
        self.total_tokens: int = 0
        self.prompt_tokens: int = 0
        self.completion_tokens: int = 0
        self.calls: list[dict[str, Any]] = []

    def record(self, model: str, latency_ms: int, usage: Any | None) -> None:
        pt = getattr(usage, "prompt_tokens", 0) or 0 if usage else 0
        ct = getattr(usage, "completion_tokens", 0) or 0 if usage else 0
        tt = getattr(usage, "total_tokens", pt + ct) or (pt + ct) if usage else 0
        self.prompt_tokens += pt
        self.completion_tokens += ct
        self.total_tokens += tt
        self.calls.append({"model": model, "latency_ms": latency_ms, "tokens": tt})


def _extract_json_block(text: str) -> dict[str, Any] | None:
    """Extract a JSON object from raw LLM output or markdown fences."""
    if not text:
        return None
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        brace_start = cleaned.find("{")
        brace_end = cleaned.rfind("}")
        if brace_start != -1 and brace_end > brace_start:
            cleaned = cleaned[brace_start : brace_end + 1]
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def _build_litellm_targets(preferred_model: str) -> list[dict[str, Any]]:
    """Build ordered LiteLLM model targets starting with NVIDIA NIM."""
    targets: list[dict[str, Any]] = []
    if settings.nvidia_api_key:
        chain = [preferred_model]
        for fallback in [settings.tool_model, settings.worker_model]:
            if fallback not in chain:
                chain.append(fallback)
        for m in chain:
            targets.append(
                {
                    "litellm_model": f"openai/{m}",
                    "display_model": m,
                    "api_base": settings.nvidia_base_url,
                    "api_key": settings.nvidia_api_key,
                }
            )
    if settings.openrouter_api_key:
        targets.append(
            {
                "litellm_model": "openrouter/meta-llama/llama-3.3-70b-instruct",
                "display_model": "openrouter/llama-3.3-70b",
                "api_base": None,
                "api_key": settings.openrouter_api_key,
            }
        )
    if settings.ollama_base_url:
        targets.append(
            {
                "litellm_model": "ollama/llama3.2",
                "display_model": "ollama/llama3.2",
                "api_base": settings.ollama_base_url,
                "api_key": "ollama",
            }
        )
    return targets


async def nim_chat_completion(
    messages: list[dict[str, Any]],
    model: str | None = None,
    max_tokens: int = 1400,
    temperature: float = 0.2,
    tools: list[dict[str, Any]] | None = None,
    usage_tracker: GatewayUsage | None = None,
    disable_thinking: bool = False,
) -> dict[str, Any]:
    """Call NVIDIA NIM through LiteLLM with safe fallback and reasoning capture."""
    chosen_model = model or settings.brain_model
    targets = _build_litellm_targets(chosen_model)
    last_error = "No LLM credentials configured."

    for target in targets:
        t0 = time.perf_counter()
        try:
            kwargs: dict[str, Any] = {
                "model": target["litellm_model"],
                "messages": messages,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "api_key": target["api_key"],
                "timeout": 40,
            }
            if target["api_base"]:
                kwargs["api_base"] = target["api_base"]
            if tools:
                kwargs["tools"] = tools
            if disable_thinking and target["display_model"].startswith("nvidia/"):
                kwargs["extra_body"] = {"chat_template_kwargs": {"enable_thinking": False}}

            resp = await litellm.acompletion(**kwargs)
            latency_ms = int((time.perf_counter() - t0) * 1000)
            if usage_tracker is not None:
                usage_tracker.record(target["display_model"], latency_ms, getattr(resp, "usage", None))

            choice = resp.choices[0].message
            content = getattr(choice, "content", None) or ""
            reasoning = getattr(choice, "reasoning_content", None) or ""
            tool_calls = getattr(choice, "tool_calls", None) or []

            # Some reasoning models place final text only after reasoning if tokens were tight;
            # keep both clearly separated.
            return {
                "ok": True,
                "model": target["display_model"],
                "content": content.strip(),
                "reasoning": reasoning.strip(),
                "tool_calls": tool_calls,
                "latency_ms": latency_ms,
                "tokens": getattr(getattr(resp, "usage", None), "total_tokens", 0) or 0,
            }
        except Exception as exc:  # noqa: BLE001
            last_error = f"{target['display_model']}: {exc}"
            continue

    return {
        "ok": False,
        "model": chosen_model,
        "content": "",
        "reasoning": "",
        "tool_calls": [],
        "latency_ms": 0,
        "tokens": 0,
        "error": last_error,
    }


async def nim_json_completion(
    system_prompt: str,
    user_prompt: str,
    model: str | None = None,
    max_tokens: int = 1800,
    usage_tracker: GatewayUsage | None = None,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Request structured JSON output from NIM Brain and parse safely."""
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    res = await nim_chat_completion(
        messages=messages,
        model=model,
        max_tokens=max_tokens,
        temperature=0.15,
        usage_tracker=usage_tracker,
        disable_thinking=True,
    )
    parsed = _extract_json_block(res.get("content", ""))
    if parsed is None and res.get("reasoning"):
        parsed = _extract_json_block(res["reasoning"])
    return parsed, res


async def nim_embed_texts(texts: list[str], input_type: str = "passage") -> list[list[float]]:
    """Compute embeddings via NVIDIA NIM nvidia/nemotron-3.5-embed-1b."""
    if not texts:
        return []
    if not settings.nvidia_api_key:
        raise RuntimeError("NVIDIA_API_KEY missing for NIM embeddings.")

    headers = {
        "Authorization": f"Bearer {settings.nvidia_api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.embed_model,
        "input": texts,
        "input_type": input_type,
        "encoding_format": "float",
        "truncate": "END",
    }
    async with httpx.AsyncClient(timeout=25.0) as client:
        resp = await client.post(f"{settings.nvidia_base_url}/embeddings", headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
    items = sorted(data.get("data", []), key=lambda x: x.get("index", 0))
    return [item["embedding"] for item in items]


async def nim_translate_summary(
    text: str,
    target_language: str,
    usage_tracker: GatewayUsage | None = None,
) -> str:
    """Translate commuter summary to Kannada (kn) or Hindi (hi) via NVIDIA NIM."""
    if target_language == "en" or not text.strip():
        return text

    if target_language == "hi":
        res = await nim_chat_completion(
            messages=[
                {"role": "system", "content": "en-hi"},
                {"role": "user", "content": text},
            ],
            model=settings.translate_model,
            max_tokens=700,
            temperature=0.1,
            usage_tracker=usage_tracker,
        )
        if res.get("ok") and res.get("content"):
            return res["content"]

    lang_name = {"kn": "Kannada", "hi": "Hindi"}.get(target_language, "English")
    messages = [
        {
            "role": "system",
            "content": (
                f"You are a clear Bengaluru public transit translator. Translate the commuter guidance "
                f"faithfully into pure, natural {lang_name} script only. Preserve bus numbers (like MF-3, 500D) "
                f"and station names clearly. Output only the translated text."
            ),
        },
        {"role": "user", "content": text},
    ]
    res_llm = await nim_chat_completion(
        messages=messages,
        model=settings.tool_model,
        max_tokens=700,
        temperature=0.1,
        usage_tracker=usage_tracker,
        disable_thinking=True,
    )
    return res_llm.get("content") or text
