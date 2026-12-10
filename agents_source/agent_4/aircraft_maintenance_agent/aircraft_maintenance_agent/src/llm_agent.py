"""LLM layer for the Aircraft Maintenance Agent.

The ML models (src/model.py) make the predictions. The LLM is the *reasoning/communication*
layer on top: it decides which tools to call (tool use), reads their results, and answers the
engineer's question or writes a shift briefing in plain language.

Backends (chosen automatically, or force one with LLM_BACKEND=ollama|claude|offline):
  1. Ollama   - FREE local LLM (default model llama3.2), no key, runs offline once downloaded.
  2. Claude   - if ANTHROPIC_API_KEY is set (and `pip install anthropic`).
  3. Offline  - keyword fallback (no LLM) so the project never breaks.
Env overrides: OLLAMA_MODEL, OLLAMA_HOST, ANTHROPIC_MODEL.
"""
import json
import os
import re
import urllib.request

from .config import RISK_ORDER

DEFAULT_MODEL = "claude-sonnet-5-5"
MAX_TOOL_ROUNDS = 6

SYSTEM_PROMPT = """You are an aircraft maintenance assistant for a line-maintenance team.
You have tools backed by a machine-learning failure-prediction system. Rules:
- Answer ONLY from tool results. Never invent unit IDs, tail numbers, probabilities or RUL values.
- RUL is in flight cycles. 'failure_probability' is the chance of failure within 30 cycles.
- Be concise and prioritise by risk. Quote the evidence (drifting sensors) and recommended action.
- You support, not replace, certified engineers: maintenance decisions need qualified sign-off.
- If a tool returns an error or the data is missing, say so."""

TOOLS = [
    {
        "name": "get_fleet_summary",
        "description": "Count of components by risk level (overall and per component type).",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "list_top_risks",
        "description": "List the highest-risk components, optionally filtered by aircraft tail "
                       "number or component type.",
        "input_schema": {
            "type": "object",
            "properties": {
                "n": {"type": "integer", "description": "How many to return (default 5)"},
                "tail_number": {"type": "string", "description": "e.g. N105AX"},
                "component": {"type": "string",
                              "description": "engine, hydraulic_pump, landing_gear_actuator, "
                                             "brake_assembly or apu_starter"},
            },
        },
    },
    {
        "name": "assess_unit",
        "description": "Full risk assessment of one component unit (probability, RUL, evidence, "
                       "recommended action).",
        "input_schema": {
            "type": "object",
            "properties": {"unit_id": {"type": "string", "description": "e.g. U0173"}},
            "required": ["unit_id"],
        },
    },
]


class ToolBox:
    """Executes the agent's tools against the current fleet snapshot."""

    def __init__(self, agent, snapshot_df):
        self.results = {}
        for _, u in snapshot_df.groupby("unit_id"):
            a = agent.assess(u)
            self.results[a.unit_id] = a
        self.ranked = sorted(self.results.values(),
                             key=lambda a: (-RISK_ORDER.index(a.risk), a.predicted_rul))

    def run(self, name, args):
        try:
            if name == "get_fleet_summary":
                return self.get_fleet_summary()
            if name == "list_top_risks":
                return self.list_top_risks(**args)
            if name == "assess_unit":
                return self.assess_unit(**args)
            return {"error": f"unknown tool {name}"}
        except Exception as e:  # tool errors go back to the model, not crash the loop
            return {"error": str(e)}

    def get_fleet_summary(self):
        overall, per = {}, {}
        for a in self.results.values():
            overall[a.risk] = overall.get(a.risk, 0) + 1
            per.setdefault(a.component, {}).setdefault(a.risk, 0)
            per[a.component][a.risk] += 1
        return {"components_total": len(self.results), "by_risk": overall, "by_component": per}

    def list_top_risks(self, n=5, tail_number=None, component=None):
        rows = [a for a in self.ranked if a.risk != "LOW"]
        if tail_number:
            rows = [a for a in rows if a.tail_number.upper() == tail_number.upper()]
        if component:
            rows = [a for a in rows if a.component == component]
        return [a.to_dict() for a in rows[: int(n)]]

    def assess_unit(self, unit_id):
        a = self.results.get(unit_id.upper())
        return a.to_dict() if a else {"error": f"unit {unit_id} not found"}


def _http_post(url, payload, timeout=300):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def _ollama_available(host):
    try:
        urllib.request.urlopen(host + "/api/tags", timeout=1).read()
        return True
    except Exception:
        return False


class LLMMaintenanceAgent:
    """One agent, three possible brains (Ollama / Claude / offline fallback).

    `client` (Claude) and `ollama_post` (Ollama HTTP function) can be injected for testing.
    """

    def __init__(self, toolbox, client=None, model=None, backend=None, ollama_post=None):
        self.toolbox = toolbox
        self.client = client
        self.ollama_host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
        self.ollama_post = ollama_post
        choice = (backend or os.environ.get("LLM_BACKEND", "auto")).lower()

        if client is not None:
            self.mode = "claude"
        elif ollama_post is not None:
            self.mode = "ollama"
        elif choice in ("auto", "ollama") and _ollama_available(self.ollama_host):
            self.mode = "ollama"
        elif choice in ("auto", "claude") and self._make_claude():
            self.mode = "claude"
        else:
            self.mode = "offline"

        if self.mode == "ollama":
            self.model = model or os.environ.get("OLLAMA_MODEL", "llama3.2")
            self.ollama_post = self.ollama_post or (lambda path, body: _http_post(self.ollama_host + path, body))
        else:
            self.model = model or os.environ.get("ANTHROPIC_MODEL", DEFAULT_MODEL)

    def _make_claude(self):
        if not os.environ.get("ANTHROPIC_API_KEY"):
            return False
        try:
            import anthropic
            self.client = anthropic.Anthropic()
            return True
        except ImportError:
            return False

    @property
    def online(self):
        return self.mode != "offline"

    def ask(self, question):
        if self.mode == "claude":
            return self._ask_claude(question)
        if self.mode == "ollama":
            return self._ask_ollama(question)
        return OfflineResponder(self.toolbox).ask(question)

    # ---------- Claude ----------
    def _ask_claude(self, question):
        messages = [{"role": "user", "content": question}]
        for _ in range(MAX_TOOL_ROUNDS):
            resp = self.client.messages.create(
                model=self.model, max_tokens=1024, system=SYSTEM_PROMPT,
                tools=TOOLS, messages=messages)
            if resp.stop_reason != "tool_use":
                return "".join(b.text for b in resp.content if b.type == "text").strip()
            messages.append({"role": "assistant", "content": resp.content})
            tool_results = []
            for block in resp.content:
                if block.type == "tool_use":
                    out = self.toolbox.run(block.name, block.input or {})
                    tool_results.append({"type": "tool_result", "tool_use_id": block.id,
                                         "content": json.dumps(out)})
            messages.append({"role": "user", "content": tool_results})
        return "Stopped: too many tool-call rounds without a final answer."

    # ---------- Ollama (local LLM) ----------
    def _ollama_tools(self):
        return [{"type": "function",
                 "function": {"name": t["name"], "description": t["description"],
                              "parameters": t["input_schema"]}} for t in TOOLS]

    def _ask_ollama(self, question):
        # Small local models can skip tools, so the fleet summary is also placed in context.
        context = json.dumps({"fleet_summary": self.toolbox.get_fleet_summary(),
                              "top_risks": self.toolbox.list_top_risks(n=5)})
        messages = [{"role": "system", "content": SYSTEM_PROMPT + "\nCurrent fleet data: " + context},
                    {"role": "user", "content": question}]
        for _ in range(MAX_TOOL_ROUNDS):
            resp = self.ollama_post("/api/chat", {
                "model": self.model, "messages": messages, "tools": self._ollama_tools(),
                "stream": False, "options": {"temperature": 0.2}})
            msg = resp["message"]
            calls = msg.get("tool_calls") or []
            if not calls:
                return (msg.get("content") or "").strip()
            messages.append(msg)
            for c in calls:
                fn = c["function"]
                args = fn.get("arguments") or {}
                if isinstance(args, str):
                    args = json.loads(args or "{}")
                out = self.toolbox.run(fn["name"], args)
                messages.append({"role": "tool", "tool_name": fn["name"], "content": json.dumps(out)})
        return "Stopped: too many tool-call rounds without a final answer."

    def briefing(self):
        q = ("Write a shift maintenance briefing for the maintenance control centre: first the "
             "fleet summary, then the 5 most urgent components with evidence, action and "
             "deadline. Max 200 words.")
        return self.ask(q)


class OfflineResponder:
    """Keyword-based fallback (no LLM) so the CLI works without an API key."""

    def __init__(self, toolbox):
        self.tb = toolbox

    @staticmethod
    def _fmt(a):
        due = "immediately" if a["due_within_cycles"] == 0 else f"within {a['due_within_cycles']} cycles"
        ev = "; ".join(a["drivers"]) or "model trend"
        return (f"[{a['risk']}] {a['tail_number']} {a['component']} ({a['unit_id']}): "
                f"P(fail<=30 cycles)={a['failure_probability']:.2f}, RUL~{a['predicted_rul']:.0f} cycles. "
                f"Evidence: {ev}. Action ({due}): {a['recommendation']}")

    def ask(self, question):
        q = question.lower()
        m = re.search(r"u\d{4}", q)
        if m:
            a = self.tb.assess_unit(m.group(0))
            return a["error"] if "error" in a else self._fmt(a)
        tail = re.search(r"n\d+ax", q)
        if tail:
            rows = self.tb.list_top_risks(n=10, tail_number=tail.group(0))
            return "\n".join(self._fmt(a) for a in rows) or "No elevated-risk components on that aircraft."
        if any(w in q for w in ("summary", "overview", "fleet", "briefing")):
            s = self.tb.get_fleet_summary()
            top = self.tb.list_top_risks(n=5)
            return (f"Fleet: {s['components_total']} components. Risk counts: {s['by_risk']}.\nTop risks:\n"
                    + "\n".join(self._fmt(a) for a in top))
        n = re.search(r"\d+", q)
        rows = self.tb.list_top_risks(n=int(n.group(0)) if n else 5)
        return "\n".join(self._fmt(a) for a in rows)
