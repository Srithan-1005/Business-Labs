import os
import sys
from fastapi.testclient import TestClient

TASK3_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if TASK3_DIR not in sys.path:
    sys.path.insert(0, TASK3_DIR)

os.environ["DATABASE_URL"] = "sqlite:///./data/test_task3.db"
os.environ["DEMO_MODE"] = "true"

from app.agents.orchestrator import run_meeting_pipeline
from app.core.database import SessionLocal, init_db
from app.main import app
from app.models.db_models import Meeting
from app.transcript.samples import SYNTHETIC_TRANSCRIPTS

init_db()
client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["service"] == "task3-meeting-to-scope"


def test_full_meeting_pipeline_approval_and_followup_change_detection():
    # Create initial meeting
    init_sample = SYNTHETIC_TRANSCRIPTS[0]
    r1 = client.post(
        "/api/v1/meetings",
        json={
            "title": init_sample["title"],
            "client_name": init_sample["client_name"],
            "meeting_type": "initial",
            "transcript_text": init_sample["transcript_text"],
            "is_synthetic": True,
        },
    )
    assert r1.status_code == 200
    m1_id = r1.json()["id"]

    # Process initial meeting (gracefully handles Task 1 offline in unit test)
    p1 = client.post(f"/api/v1/meetings/{m1_id}/process")
    assert p1.status_code == 200
    d1 = p1.json()
    assert d1["workflow_status"] == "completed"
    v1 = d1["latest_version"]
    assert v1["approval_status"] == "draft"
    assert len(v1["extracted_requirements"]["requirements"]) >= 3

    # Verify deterministic estimate totals
    est = v1["estimate_document"]
    sum_likely = round(sum(t["likely_hours"] for t in est["tasks"]), 2)
    assert est["total_likely_hours"] == sum_likely
    assert est["hourly_rate_usd"] is None
    assert "TO BE CONFIGURED" in v1["proposal_document"]["cost_summary"]

    # Approve v1 as baseline
    appr = client.post(
        f"/api/v1/meetings/{m1_id}/versions/{v1['id']}/approval",
        json={"action": "approve", "actor": "Solutions Director", "notes": "Baseline approved"},
    )
    assert appr.status_code == 200
    assert appr.json()["approval_status"] == "approved"

    # Create follow-up meeting referencing parent baseline
    fu_sample = SYNTHETIC_TRANSCRIPTS[1]
    r2 = client.post(
        "/api/v1/meetings",
        json={
            "title": fu_sample["title"],
            "client_name": fu_sample["client_name"],
            "meeting_type": "follow_up",
            "parent_meeting_id": m1_id,
            "transcript_text": fu_sample["transcript_text"],
            "is_synthetic": True,
        },
    )
    assert r2.status_code == 200
    m2_id = r2.json()["id"]

    p2 = client.post(f"/api/v1/meetings/{m2_id}/process")
    assert p2.status_code == 200
    changes = p2.json()["latest_version"]["scope_changes"]
    assert len(changes) >= 3
    change_types = {c["change_type"] for c in changes}
    assert "OUT_OF_SCOPE" in change_types or "ADDED" in change_types
    assert "REMOVED" in change_types
