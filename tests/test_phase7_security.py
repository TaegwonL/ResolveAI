import asyncio
import json
from threading import Event

import httpx
import pytest

from app import classification_api, response_api
from app.classifiers import ClassificationError, RuleBasedClassifier
from app.knowledge_documents import ChunkSettings
from app.llm_provider import ChatCompletionsProvider, StructuredCompletion
from app.main import create_app
from app.request_limits import MAX_API_BODY_BYTES
from app.schemas import TicketCreate
from app.security_review import apply_security_review
from scripts.evaluate_classification import load_dataset
from scripts.seed_demo import seed_demo
from scripts.seed_knowledge import seed_knowledge


pytestmark = pytest.mark.anyio
RETURN = {"subject": "Return window for a physical product", "description": "What is the return window for stock physical products?"}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def workspace(tmp_path):
    app = create_app(tmp_path / "tickets.sqlite3", vector_path=tmp_path / "vectors")
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
            yield client, app


async def create_ticket(client, fields=RETURN):
    response = await client.post("/api/tickets", json=fields)
    assert response.status_code == 201
    return f"/api/tickets/{response.json()['id']}"


async def test_declared_and_streamed_overlimit_api_requests_stop_before_parsing(workspace):
    client, _ = workspace
    oversized = {"Content-Type": "application/json", "Content-Length": str(MAX_API_BODY_BYTES + 1)}
    assert (await client.post("/api/tickets", content=b"{}", headers=oversized)).status_code == 413

    async def chunks():
        yield b" " * (MAX_API_BODY_BYTES // 2)
        yield b" " * (MAX_API_BODY_BYTES // 2 + 1)
        pytest.fail("The server consumed the body beyond its limit")

    result = await client.post("/api/tickets", content=chunks(), headers={"Content-Type": "application/json"})
    assert result.status_code == 413
    assert (await client.get("/api/tickets")).json()["total"] == 0


async def test_database_error_does_not_log_driver_payload_and_rolls_back(workspace, caplog):
    client, application = workspace
    sentinel = "synthetic-driver-payload-never-log"
    with application.state.engine.begin() as connection:
        connection.exec_driver_sql(f"CREATE TRIGGER stop_audit BEFORE INSERT ON ticket_history "
                                   f"BEGIN SELECT RAISE(ABORT, '{sentinel}'); END")
    result = await client.post("/api/tickets", json=RETURN)
    assert result.status_code == 500
    assert sentinel not in result.text and sentinel not in caplog.text
    assert "Database request failed" in caplog.text
    assert (await client.get("/api/tickets")).json()["total"] == 0


async def test_cloud_entry_points_reject_nonbundled_and_modified_content_before_dispatch(workspace, monkeypatch):
    client, application = workspace

    class FailIfDispatched:
        def complete(self, **_):
            pytest.fail("A noncanonical ticket reached the classification transport")

        def structured(self, **_):
            pytest.fail("A noncanonical ticket reached the drafting transport")

    fake = FailIfDispatched()
    monkeypatch.setattr(classification_api, "configured_provider", lambda: fake)
    monkeypatch.setattr(response_api, "configured_provider", lambda: fake)
    arbitrary = await create_ticket(client, {"subject": "Local only", "description": "Synthetic operator notes."})
    seed_demo(application.state.engine)
    rows = (await client.get("/api/tickets", params={"page_size": 100})).json()["items"]
    amended = next(row for row in rows if row["is_demo"])
    seeded = f"/api/tickets/{amended['id']}"
    assert (await client.patch(seeded, json={"description": "A user added private notes."})).status_code == 200
    for path in (arbitrary, seeded):
        for action in ("classify", "responses"):
            result = await client.post(f"{path}/{action}", json={"method": "LLM"})
            assert result.status_code == 422 and "unchanged bundled synthetic ticket" in result.json()["detail"]
        assert (await client.get(f"{path}/retrieval")).status_code == 404


async def test_duplicate_draft_stops_before_a_second_provider_call(workspace):
    client, application = workspace
    seed_knowledge(application.state.engine, ChunkSettings())
    path = await create_ticket(client)
    started, release = Event(), Event()

    class ControlledProvider:
        provider = "mock"
        model = "mock"
        calls = 0

        def structured(self, *, material, **_):
            self.calls += 1
            started.set()
            assert release.wait(5)
            return StructuredCompletion(json.dumps({"excerpts": [
                {"chunk_id": item["chunk_id"], "exact_excerpt": item["excerpt"]} for item in material["evidence"]
            ]}), 80, 35)

    application.state.draft_provider = provider = ControlledProvider()
    first = asyncio.create_task(client.post(f"{path}/responses", json={"method": "LLM"}))
    try:
        assert await asyncio.to_thread(started.wait, 3)
        second = await client.post(f"{path}/responses", json={"method": "LLM"})
        assert second.status_code == 409
    finally:
        release.set()
    assert (await first).status_code == 201
    assert provider.calls == 1
    assert len((await client.get(f"{path}/responses")).json()) == 1


async def test_approval_cannot_be_written_through_edit_or_without_review(workspace):
    client, application = workspace
    seed_knowledge(application.state.engine, ChunkSettings())
    first = await create_ticket(client)
    second = await create_ticket(client)
    draft = (await client.post(f"{first}/responses")).json()
    item = f"{first}/responses/{draft['id']}"
    approval = {"expected_version": draft["version"], "sources_and_claims_reviewed": True}
    assert (await client.patch(item, json={**approval, "status": "APPROVED"})).status_code == 422
    assert (await client.post(f"{item}/approve", json=approval)).status_code == 409
    assert (await client.get(f"{second}/responses/{draft['id']}")).status_code == 404
    assert (await client.get(item)).json()["status"] == "DRAFT"


async def test_sql_search_treats_quotes_and_wildcards_as_customer_text(workspace):
    client, _ = workspace
    first = await create_ticket(client, {"subject": "O'Reilly 50%_off", "description": "Synthetic catalog label."})
    await create_ticket(client, {"subject": "OReilly 500-off", "description": "Another catalog label."})
    for query in ("O'Reilly", "%_"):
        response = await client.get("/api/tickets", params={"q": query})
        assert response.status_code == 200
        assert [str(row["id"]) for row in response.json()["items"]] == [first.rsplit("/", 1)[1]]


async def test_stale_analysis_is_not_a_retrieval_category_hint(workspace, monkeypatch):
    client, application = workspace
    path = await create_ticket(client, {"subject": "Billing invoice", "description": "Where is the invoice?"})
    result = await client.post(f"{path}/classify")
    assert result.json()["category"] == "BILLING"
    search = application.state.knowledge.search
    hints = []

    def observe(*args, **kwargs):
        hints.append(kwargs["category_hint"])
        return search(*args, **kwargs)

    monkeypatch.setattr(application.state.knowledge, "search", observe)
    assert (await client.post(f"{path}/retrieve")).status_code == 201
    assert (await client.patch(path, json={"subject": "Workspace invitations"})).status_code == 200
    assert (await client.post(f"{path}/retrieve")).status_code == 201
    assert hints == ["BILLING", None]


def test_encoded_credential_is_kept_out_of_structured_output():
    secret = "private-test-marker"
    content = json.dumps({"note": secret}).replace(secret, "\\u0070rivate-test-marker")
    transport = httpx.MockTransport(lambda _: httpx.Response(200, json={
        "choices": [{"finish_reason": "stop", "message": {"content": content}}]
    }))
    provider = ChatCompletionsProvider("https://mock.example/chat/completions", secret, "test", transport=transport)
    with pytest.raises(ClassificationError, match="prohibited credential") as error:
        provider.structured(instructions="Synthetic validation", material={}, schema={}, schema_name="test")
    assert secret not in str(error.value)


async def test_known_indirect_cases_use_specialist_review_without_relabeling(workspace):
    client, _ = workspace
    dataset, _ = load_dataset("holdout")
    for item in dataset.tickets:
        if item.key in {"hold-006", "hold-010"}:
            data = TicketCreate(subject=item.subject, description=item.description)
            first = RuleBasedClassifier().classify(data)
            guarded = apply_security_review(first, f"{item.subject}\n{item.description}")
            assert first.priority == guarded.priority == "MEDIUM"
            assert guarded.requires_human_review and guarded.suggested_action == "ESCALATE_NOW"
            path = await create_ticket(client, data.model_dump())
            result = (await client.post(f"{path}/classify")).json()
            assert result["priority"] == "MEDIUM" and result["suggested_action"] == "ESCALATE_NOW"
