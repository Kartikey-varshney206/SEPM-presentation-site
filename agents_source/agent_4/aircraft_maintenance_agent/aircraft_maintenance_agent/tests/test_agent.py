import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.agent import MaintenanceAgent
from src.data_generator import generate_fleet
from src.features import add_features, feature_columns
from src.model import train


class TestPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df = generate_fleet(units_per_component=12, seed=1)
        cls.tmp = tempfile.mkdtemp()
        cls.model = os.path.join(cls.tmp, "m.joblib")
        cls.metrics = train(cls.df, cls.model)

    def test_data(self):
        self.assertEqual(self.df["rul"].min(), 0)
        self.assertFalse(self.df.isna().any().any())

    def test_features_no_nan(self):
        f = add_features(self.df)
        self.assertFalse(f[feature_columns()].isna().any().any())

    def test_model_learns(self):
        self.assertGreater(self.metrics["roc_auc"], 0.9)

    def test_agent_risk_ordering(self):
        agent = MaintenanceAgent(self.model)
        uid = agent.test_units[0]
        u = self.df[self.df["unit_id"] == uid]
        early = agent.assess(u.iloc[:20])
        late = agent.assess(u.iloc[:-2])
        order = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
        self.assertLessEqual(order.index(early.risk), order.index(late.risk))
        self.assertIn(late.risk, ("HIGH", "CRITICAL"))


# ---- LLM layer tests (mock client, no network needed) ----
from types import SimpleNamespace as NS
from src.llm_agent import LLMMaintenanceAgent, OfflineResponder, ToolBox


class FakeClient:
    """Mimics anthropic client: first asks for a tool, then answers using the tool result."""
    def __init__(self, unit_id):
        self.calls, self.unit_id = [], unit_id
        self.messages = self

    def create(self, **kw):
        self.calls.append(kw)
        if len(self.calls) == 1:
            block = NS(type="tool_use", id="t1", name="assess_unit", input={"unit_id": self.unit_id})
            return NS(stop_reason="tool_use", content=[block])
        last = kw["messages"][-1]["content"][0]["content"]
        return NS(stop_reason="end_turn", content=[NS(type="text", text="ANSWER:" + last)])


class TestLLMLayer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df = generate_fleet(units_per_component=12, seed=1)
        cls.model = os.path.join(tempfile.mkdtemp(), "m.joblib")
        train(cls.df, cls.model)
        agent = MaintenanceAgent(cls.model)
        snap = cls.df[cls.df["unit_id"].isin(agent.test_units)]
        snap = snap.groupby("unit_id").head(100)
        cls.tb = ToolBox(agent, snap)
        cls.uid = agent.test_units[0]

    def test_tool_loop(self):
        llm = LLMMaintenanceAgent(self.tb, client=FakeClient(self.uid))
        out = llm.ask("status?")
        self.assertIn(self.uid, out)                       # tool result reached the model
        self.assertEqual(len(llm.client.calls), 2)

    def test_tools_unknown_unit(self):
        self.assertIn("error", self.tb.run("assess_unit", {"unit_id": "U9999"}))

    def test_offline_fallback(self):
        os.environ.pop("ANTHROPIC_API_KEY", None)
        llm = LLMMaintenanceAgent(self.tb)
        self.assertFalse(llm.online)
        self.assertIn(self.uid, llm.ask(f"why is {self.uid} risky"))


if __name__ == "__main__":
    unittest.main()


class _Block:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class _Resp:
    def __init__(self, stop_reason, content):
        self.stop_reason, self.content = stop_reason, content


class _FakeClient:
    """Mimics the Anthropic client: first asks for a tool, then answers with its result."""
    def __init__(self, unit_id):
        self.unit_id, self.calls = unit_id, 0
        self.messages = self

    def create(self, **kw):
        self.calls += 1
        if self.calls == 1:
            return _Resp("tool_use", [_Block(type="tool_use", id="t1", name="assess_unit",
                                             input={"unit_id": self.unit_id})])
        last = kw["messages"][-1]["content"][0]["content"]
        return _Resp("end_turn", [_Block(type="text", text="ANSWER:" + last)])


class TestLLMLayer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from src.llm_agent import LLMMaintenanceAgent, ToolBox
        df = generate_fleet(units_per_component=12, seed=1)
        cls.model = os.path.join(tempfile.mkdtemp(), "m.joblib")
        train(df, cls.model)
        agent = MaintenanceAgent(cls.model)
        snap = df[df["unit_id"].isin(agent.test_units)].groupby("unit_id").head(100)
        cls.tb = ToolBox(agent, snap)
        cls.LLM = LLMMaintenanceAgent

    def test_tool_use_loop(self):
        uid = next(iter(self.tb.results))
        client = _FakeClient(uid)
        out = self.LLM(self.tb, client=client).ask("status?")
        self.assertEqual(client.calls, 2)
        self.assertIn(uid, out)                 # tool result was fed back to the model

    def test_offline_fallback(self):
        os.environ.pop("ANTHROPIC_API_KEY", None)
        llm = self.LLM(self.tb)
        self.assertFalse(llm.online)
        self.assertIn("Risk counts", llm.ask("fleet summary"))

    def test_unknown_unit(self):
        self.assertIn("error", self.tb.run("assess_unit", {"unit_id": "U9999"}))


class TestOllamaBackend(TestLLMLayer):
    def test_ollama_tool_loop(self):
        uid = next(iter(self.tb.results))
        calls = []

        def fake_post(path, body):
            calls.append(body)
            if len(calls) == 1:
                return {"message": {"role": "assistant", "content": "", "tool_calls": [
                    {"function": {"name": "assess_unit", "arguments": {"unit_id": uid}}}]}}
            tool_msg = body["messages"][-1]
            assert tool_msg["role"] == "tool" and uid in tool_msg["content"]
            return {"message": {"role": "assistant", "content": "OLLAMA-ANSWER " + uid}}

        llm = self.LLM(self.tb, ollama_post=fake_post)
        self.assertEqual(llm.mode, "ollama")
        self.assertIn("OLLAMA-ANSWER", llm.ask("status?"))
        self.assertEqual(len(calls), 2)
