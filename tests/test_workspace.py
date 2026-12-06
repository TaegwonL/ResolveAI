import json
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import create_app
from app.knowledge_documents import ChunkSettings
from scripts.seed_knowledge import seed_knowledge


pytestmark = pytest.mark.anyio
RETURN = {"subject": "Return window for a physical product", "description": "What is the return window for stock physical products?"}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def workspace(tmp_path):
    app = create_app(tmp_path / "workspace.sqlite3", vector_path=tmp_path / "vectors")
    async with app.router.lifespan_context(app):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
            yield client, app.state.engine


async def test_workspace_dashboard_has_real_counts_queues_and_latency(workspace):
    client, engine = workspace
    empty = (await client.get("/api/workspace/dashboard")).json()
    assert empty["tickets"]["total"] == empty["high_priority"] == empty["active_documents"] == 0
    assert empty["review_queue"] == empty["priority_inbox"] == empty["recent_activity"] == []
    assert all(item == {"samples": 0, "mean_ms": None} for item in empty["recorded_latency"].values())

    seed_knowledge(engine, ChunkSettings())
    ticket = (await client.post("/api/tickets", json=RETURN)).json()
    route = f"/api/tickets/{ticket['id']}"
    assert (await client.patch(route, json={"category": "PRODUCT", "priority": "HIGH"})).status_code == 200
    assert (await client.post(f"{route}/classify")).status_code == 201
    assert (await client.post(f"{route}/retrieve")).status_code == 201
    draft = (await client.post(f"{route}/responses")).json()
    path = f"{route}/responses/{draft['id']}"
    review = await client.post(f"{path}/review", json={"expected_version": draft["version"]})
    assert review.status_code == 200
    data = (await client.get("/api/workspace/dashboard")).json()
    assert data["tickets"]["total"] == data["by_category"]["PRODUCT"] == data["by_priority"]["HIGH"] == 1
    assert data["awaiting_review"] == data["high_priority"] == 1
    assert data["active_documents"] == 12
    assert data["review_queue"][0]["id"] == data["priority_inbox"][0]["id"] == ticket["id"]
    assert data["recent_activity"][0]["action"] == "RESPONSE_SUBMITTED"
    assert all(item["samples"] >= 1 and item["mean_ms"] >= 0 for item in data["recorded_latency"].values())
    approved = await client.post(f"{path}/approve", json={"expected_version": review.json()["version"],
                                                       "sources_and_claims_reviewed": True})
    assert approved.status_code == 200
    after = (await client.get("/api/workspace/dashboard")).json()
    assert after["responses"]["by_status"]["APPROVED"] == 1 and after["awaiting_review"] == 0


async def test_workspace_settings_report_configuration_without_exporting_credential(workspace, monkeypatch):
    client, _ = workspace
    for name in ("OPENAI_API_KEY", "RESOLVEAI_LLM_API_KEY", "LLM_API_KEY", "RESOLVEAI_LLM_MODEL", "LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("RESOLVEAI_LLM_ENABLED", "false")
    missing = (await client.get("/api/workspace/settings")).json()
    assert missing["mode"] == "DEMO" and not missing["live_configured"] and not missing["key_present"]
    assert missing["version"] == (await client.get("/openapi.json")).json()["info"]["version"] == "1.0.0-rc.4"
    secret = "synthetic-credential-for-metadata-test"
    monkeypatch.setenv("OPENAI_API_KEY", secret)
    monkeypatch.setenv("RESOLVEAI_LLM_ENABLED", "true")
    monkeypatch.setenv("RESOLVEAI_LLM_PROVIDER", "openai")
    monkeypatch.setenv("RESOLVEAI_LLM_BASE_URL", "https://api.openai.com/v1")
    monkeypatch.setenv("RESOLVEAI_LLM_MODEL", f"model-{secret}")
    private = await client.get("/api/workspace/settings")
    assert private.json()["key_present"] and private.json()["model"] is None
    assert secret not in private.text
    monkeypatch.setenv("RESOLVEAI_LLM_MODEL", "gpt-5.4-mini-2026-03-17")
    configured = (await client.get("/api/workspace/settings")).json()
    assert configured["live_configured"] and configured["model"] == "gpt-5.4-mini-2026-03-17"


async def test_evaluation_snapshot_serves_only_published_aggregates(workspace):
    client, _ = workspace
    output = await client.get("/static/evaluation-summary.json")
    assert output.status_code == 200
    report = (Path(__file__).resolve().parents[1] / "EVALUATION_REPORT.md").read_text(encoding="utf-8")
    published = output.json()
    assert published["source"] == "EVALUATION_REPORT.md"
    for key in ("classification", "retrieval", "responses", "live_classification",
                "live_llm_only", "live_llm_keyword", "live_llm_semantic"):
        assert published[key]["holdout_size"] == 30
        assert all(value in report for value in published[key]["metrics"].values())
    assert "expected_points" not in json.dumps(published)
    assert published["live_llm_only"]["metrics"]["Valid citations"] == "N/A"
    assert "hold-006" not in output.text and "draft-03" not in output.text
    assert (await client.get("/data/evaluation/response_labels.json")).status_code == 404
