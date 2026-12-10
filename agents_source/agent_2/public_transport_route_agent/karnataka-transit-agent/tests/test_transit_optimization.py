import os
import csv
import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.models.task import TaskStatus, StepStatus, VerificationStatus
from app.storage.transit_db import transit_db
from app.tools.transit_app import (
    AuditTransitDataTool,
    AssessEquityAndAccessibilityTool,
    InspectTransitNetworkTool,
)


@pytest.fixture(autouse=True)
def reset_transit():
    transit_db.reset()
    yield
    transit_db.reset()


@pytest.mark.asyncio
async def test_kengeri_to_jayanagar_metro_and_bus_routes():
    """
    User query: 'give the metro routes from kengeri to jayanagar in bangalore'
    Must return Purple Line -> Majestic (Kempegowda) -> Green Line -> Jayanagar,
    and /api/transit/journey must return multi-modal Metro + BMTC options.
    """
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Direct interactive journey endpoint
        j_res = await client.get("/api/transit/journey", params={"origin": "Kengeri", "destination": "Jayanagar", "mode": "all"})
        assert j_res.status_code == 200
        j_data = j_res.json()
        assert j_data["found"] is True
        assert j_data["origin_resolved"] == "Kengeri"
        assert j_data["destination_resolved"] == "Jayanagar"
        summaries = " | ".join(j["summary"] for j in j_data["journeys"])
        assert "PURPLE" in summaries and "GREEN" in summaries and "Majestic" in summaries

        # 2. Natural-language query via task agent (0 LLM tokens)
        t_res = await client.post("/api/tasks", json={
            "goal": "give the metro routes from kengeri to jayanagar in bangalore",
            "auto_execute": True,
        })
        assert t_res.status_code == 200
        task = t_res.json()
        assert task["status"] == TaskStatus.COMPLETED.value
        assert task["verification"]["status"] == VerificationStatus.VERIFIED.value
        assert "Kengeri" in task["final_response"]
        assert "Jayanagar" in task["final_response"]
        assert "Majestic" in task["final_response"]


@pytest.mark.asyncio
async def test_bangalore_corridor_optimization_lifecycle():
    """
    Full 6-step Bengaluru route optimization workflow across 500D, 226M, PURPLE, GREEN.
    """
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post("/api/tasks", json={
            "goal": "Optimize BMTC routes 500D and 226M with Namma Metro PURPLE and GREEN lines to reduce crowding and missed transfers",
            "auto_execute": True,
        })
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == TaskStatus.COMPLETED.value
        assert data["verification"]["status"] == VerificationStatus.VERIFIED.value

        tool_names = [s["tool_name"] for s in data["steps"]]
        assert tool_names == [
            "inspect_transit_network",
            "audit_transit_data",
            "analyze_corridor_problems",
            "compare_route_options",
            "assess_equity_and_accessibility",
            "generate_optimization_report",
        ]
        summary = data["final_response"]
        for heading in [
            "## 1. Summary",
            "## 2. Evidence",
            "## 3. Proposed changes",
            "## 4. Expected effects",
            "## 5. Trade-offs and affected passengers",
            "## 6. Assumptions and missing data",
            "## 7. Next steps",
        ]:
            assert heading in summary

        csv_path = os.path.join("app", "static", "spreadsheets", "transit_route_options.csv")
        assert os.path.exists(csv_path)
        with open(csv_path, "r", encoding="utf-8") as f:
            assert len(list(csv.reader(f))) >= 3


@pytest.mark.asyncio
async def test_transit_missing_data_never_fabricates():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post("/api/tasks", json={
            "goal": "Optimize BMTC Route 999 with current ridership and timetable data",
            "auto_execute": True,
        })
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == TaskStatus.COMPLETED.value
        audit_step = next(s for s in data["steps"] if s["tool_name"] == "audit_transit_data")
        assert audit_step["result"]["output"]["data_readiness"] == "insufficient"
        assert "999" in audit_step["result"]["output"]["missing_routes"]
        assert "Essential transit data is missing" in data["final_response"]


def test_transit_audit_catches_bangalore_contradictions():
    tool = AuditTransitDataTool()
    res = tool.execute({})
    assert res.success is True
    data = res.data
    assert data["data_readiness"] == "partial_with_gaps"
    assert len(data["contradictions"]) >= 2
    assert any("G4" in o["target"] for o in data["outdated_records"])
    assert any("356CW" in g["target"] or "KR Market" in g["target"] for g in data["gaps"])


def test_transit_equity_and_accessibility_protection():
    tool = AssessEquityAndAccessibilityTool()
    res_c = tool.execute({"proposed_option": "Option C"})
    assert res_c.success is True
    disadv = res_c.data["potentially_disadvantaged_and_mitigations"]
    assert any("older adults" in d["group"].lower() or "kr market" in d["mitigation"].lower() for d in disadv)


@pytest.mark.asyncio
async def test_authority_proposal_requires_human_approval():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post("/api/tasks", json={
            "goal": "Optimize 500D, 226M, and PURPLE and submit formal route proposal to Transport Authority for approval",
            "auto_execute": True,
        })
        assert res.status_code == 200
        task = res.json()
        assert task["status"] == TaskStatus.AWAITING_APPROVAL.value
        assert task["pending_approval"]["action"] == "submit_authority_proposal"

        appr = await client.post(f"/api/tasks/{task['task_id']}/approve", json={"approved": True})
        assert appr.status_code == 200
        assert appr.json()["status"] == TaskStatus.COMPLETED.value
        assert transit_db.submitted_proposals[0]["live_service_modified"] is False
