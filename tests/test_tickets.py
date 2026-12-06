import asyncio
import json
from collections import Counter
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import initialize_database, make_engine
from app.main import create_app
from app.models import Category, Priority, Ticket, TicketHistory
from scripts.seed_demo import DATA_FILE, seed_demo


pytestmark = pytest.mark.anyio
TICKETS = "/api/tickets"
SUMMARY = "/api/dashboard/summary"
PAYLOAD = {"subject": "Order tracking stalled", "description": "Tracking has not updated since Monday."}


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@asynccontextmanager
async def running_app(database_path: Path):
    app = create_app(database_path)
    async with app.router.lifespan_context(app):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
            yield app.state.engine, client


@pytest.fixture
async def workspace(tmp_path: Path):
    async with running_app(tmp_path / "tickets.sqlite3") as running:
        yield running


async def add_ticket(client: AsyncClient, **fields) -> dict:
    response = await client.post(TICKETS, json={**PAYLOAD, **fields})
    assert response.status_code == 201
    return response.json()


def test_database_initializes_with_indexes_and_foreign_key(tmp_path: Path):
    database_path = tmp_path / "nested" / "schema.sqlite3"
    engine = make_engine(database_path)
    try:
        initialize_database(engine)
        initialize_database(engine)
        schema = inspect(engine)
        assert database_path.is_file()
        assert set(schema.get_table_names()) == {
            "tickets", "ticket_history", "ticket_classifications", "knowledge_documents", "knowledge_chunks",
            "ticket_retrievals", "ticket_responses", "response_revisions",
        }
        assert schema.get_foreign_keys("ticket_history")[0]["referred_table"] == "tickets"
        assert {index["name"] for index in schema.get_indexes("tickets")} == {
            "ix_tickets_category", "ix_tickets_priority", "ix_tickets_status", "ix_tickets_created_id",
        }
        with pytest.raises(IntegrityError), engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO ticket_history (ticket_id, action, new_value, actor, created_at) "
                "VALUES (9999, 'CREATED', '{}', 'test', '2026-12-01 00:00:00')"
            )
    finally:
        engine.dispose()


async def test_create_and_read_ticket_with_utc_creation_history(workspace):
    _, client = workspace
    ticket = await add_ticket(client, subject="  Tracking stalled  ")
    assert ticket["subject"] == "Tracking stalled"
    assert ticket["status"] == "OPEN"
    assert ticket["allowed_statuses"] == ["IN_PROGRESS", "CLOSED"]
    assert ticket["category"] is None and ticket["priority"] is None
    assert ticket["is_demo"] is False
    assert ticket["created_at"] == ticket["updated_at"]
    assert datetime.fromisoformat(ticket["created_at"]).tzinfo == timezone.utc

    path = f"{TICKETS}/{ticket['id']}"
    response = await client.get(path)
    assert response.status_code == 200 and response.json() == ticket
    history = (await client.get(f"{path}/history")).json()
    assert history["ticket_id"] == ticket["id"]
    assert len(history["items"]) == 1
    (event,) = history["items"]
    assert event["action"] == "CREATED"
    assert event["old_value"] is None
    assert event["new_value"] == {"status": "OPEN"}
    assert event["actor"] == "local-operator"
    assert event["created_at"] == ticket["created_at"]


async def test_update_ticket_records_changes_and_preserves_unchanged_fields(workspace):
    _, client = workspace
    ticket = await add_ticket(client)
    path = f"{TICKETS}/{ticket['id']}"

    update = {"subject": "Please check dispatch", "category": "SHIPPING", "priority": "HIGH"}
    response = await client.patch(path, json=update)
    assert response.status_code == 200
    updated = response.json()
    assert {key: updated[key] for key in update} == update
    assert updated["description"] == ticket["description"]
    assert updated["status"] == "OPEN"
    assert updated["created_at"] == ticket["created_at"]
    assert updated["updated_at"] >= ticket["updated_at"]

    no_change = await client.patch(path, json=update)
    assert no_change.json() == updated
    cleared = await client.patch(path, json={"category": None})
    assert cleared.status_code == 200 and cleared.json()["category"] is None
    events = (await client.get(f"{path}/history")).json()["items"]
    assert [event["action"] for event in events] == ["CREATED", "UPDATED", "UPDATED"]
    assert events[1]["old_value"] == {"subject": ticket["subject"], "category": None, "priority": None}
    assert events[1]["new_value"] == update
    assert events[2]["old_value"] == {"category": "SHIPPING"}
    assert events[2]["new_value"] == {"category": None}


async def test_status_workflow_and_ordered_history(workspace):
    _, client = workspace
    ticket = await add_ticket(client)
    path = f"{TICKETS}/{ticket['id']}"
    statuses = ["OPEN", "IN_PROGRESS", "PENDING_REVIEW", "RESOLVED", "CLOSED"]
    for new_status in statuses[1:]:
        response = await client.patch(f"{path}/status", json={"status": new_status})
        assert response.status_code == 200
        assert response.json()["status"] == new_status

    assert response.json()["allowed_statuses"] == []
    history_response = await client.get(f"{path}/history")
    assert history_response.status_code == 200
    events = history_response.json()["items"]
    assert [event["action"] for event in events] == ["CREATED", *(["STATUS_CHANGED"] * 4)]
    assert [event["new_value"]["status"] for event in events] == statuses
    assert [event["old_value"]["status"] for event in events[1:]] == statuses[:-1]
    assert events[-1]["created_at"] == response.json()["updated_at"]


async def test_rejects_invalid_or_repeated_status_without_writing_history(workspace):
    _, client = workspace
    ticket = await add_ticket(client)
    path = f"{TICKETS}/{ticket['id']}"
    for status in ("RESOLVED", "OPEN"):
        response = await client.patch(f"{path}/status", json={"status": status})
        assert response.status_code == 409
        assert response.json() == {"detail": f"Cannot change status from OPEN to {status}"}
    assert (await client.get(path)).json() == ticket
    assert len((await client.get(f"{path}/history")).json()["items"]) == 1


@pytest.mark.parametrize("patch", [
    {}, {"subject": None}, {"description": " "}, {"category": "MADE_UP"}, {"priority": "IMMEDIATE"},
    {"status": "IN_PROGRESS"}, {"history": []}, {"actor": "operator"}, {"is_demo": True},
])
async def test_rejects_invalid_fields_and_status_bypass(workspace, patch):
    _, client = workspace
    ticket = await add_ticket(client)
    path = f"{TICKETS}/{ticket['id']}"
    response = await client.patch(path, json=patch)
    assert response.status_code == 422
    assert response.json()["detail"] == "Invalid request"
    assert response.json()["issues"]
    assert (await client.get(path)).json() == ticket
    assert len((await client.get(f"{path}/history")).json()["items"]) == 1


@pytest.mark.parametrize("payload", [
    {"subject": "  ", "description": "A description"},
    {"subject": "a" * 161, "description": "A description"},
    {"subject": "A subject", "description": "a" * 5001},
    {"subject": "A subject", "description": "text\u0000here"},
    {"subject": "Missing description"},
    {**PAYLOAD, "status": "CLOSED"},
])
async def test_rejects_invalid_creation(workspace, payload):
    _, client = workspace
    response = await client.post(TICKETS, json=payload)
    assert response.status_code == 422
    assert (await client.get(TICKETS)).json()["total"] == 0


async def test_rejects_invalid_status_query_and_id(workspace):
    _, client = workspace
    ticket = await add_ticket(client)
    path = f"{TICKETS}/{ticket['id']}"
    assert (await client.patch(f"{path}/status", json={"status": "UNKNOWN"})).status_code == 422
    for params in ({"page": 0}, {"page_size": 101}, {"sort": "unknown"}, {"status": "WRONG"}):
        assert (await client.get(TICKETS, params=params)).status_code == 422
    assert (await client.get(f"{TICKETS}/{2**63}")).status_code == 422
    assert (await client.get(f"{TICKETS}/0")).status_code == 422


async def test_missing_ticket_has_consistent_404(workspace):
    _, client = workspace
    path = f"{TICKETS}/12345"
    responses = [
        await client.get(path), await client.get(f"{path}/history"),
        await client.patch(path, json={"subject": "A new subject"}),
        await client.patch(f"{path}/status", json={"status": "IN_PROGRESS"}),
    ]
    for response in responses:
        assert response.status_code == 404
        assert response.json() == {"detail": "Ticket not found"}


async def test_searches_subject_and_description_and_combines_filters(workspace):
    _, client = workspace
    first = await add_ticket(client, subject="Dispatch stalled 100%", description="Awaiting the carrier")
    second = await add_ticket(client, subject="Invoice mismatch", description="Dispatched but billed twice")
    await add_ticket(client, subject="Cannot sign in", description="No codes arrived")
    for ticket, category, priority in [(first, "SHIPPING", "HIGH"), (second, "BILLING", "LOW")]:
        response = await client.patch(f"{TICKETS}/{ticket['id']}", json={"category": category, "priority": priority})
        assert response.status_code == 200
    assert (await client.patch(f"{TICKETS}/{first['id']}/status", json={"status": "IN_PROGRESS"})).status_code == 200

    async def ids(**params):
        response = await client.get(TICKETS, params=params)
        assert response.status_code == 200
        return [ticket["id"] for ticket in response.json()["items"]]

    assert await ids(q="DISPATCH", sort="asc") == [first["id"], second["id"]]
    assert await ids(q="%") == [first["id"]]
    assert await ids(category="BILLING") == [second["id"]]
    assert await ids(priority="HIGH") == [first["id"]]
    assert await ids(status="IN_PROGRESS") == [first["id"]]
    assert await ids(q="dispatch", category="SHIPPING", priority="HIGH", status="IN_PROGRESS") == [first["id"]]
    assert await ids(q="dispatch", category="SHIPPING", priority="LOW") == []


async def test_pagination_and_creation_sort(workspace):
    _, client = workspace
    empty = (await client.get(TICKETS)).json()
    assert empty == {"items": [], "page": 1, "page_size": 10, "total": 0}
    tickets = [await add_ticket(client, subject=f"Inquiry {number}") for number in range(3)]
    ids = [ticket["id"] for ticket in tickets]

    for page, sort, expected in [(1, "desc", ids[:0:-1]), (2, "desc", ids[:1]),
                                  (3, "desc", []), (1, "asc", ids[:2])]:
        response = await client.get(TICKETS, params={"page": page, "page_size": 2, "sort": sort})
        assert response.status_code == 200
        result = response.json()
        assert result["total"] == 3 and result["page"] == page and result["page_size"] == 2
        assert [ticket["id"] for ticket in result["items"]] == expected


async def test_dashboard_counts_database_rows_and_status_changes(workspace):
    _, client = workspace
    initial = (await client.get(SUMMARY)).json()
    assert initial == {
        "total": 0, "demo_total": 0,
        "by_status": {"OPEN": 0, "IN_PROGRESS": 0, "PENDING_REVIEW": 0, "RESOLVED": 0, "CLOSED": 0},
    }
    ticket = await add_ticket(client)
    await add_ticket(client)
    assert (await client.patch(f"{TICKETS}/{ticket['id']}/status", json={"status": "IN_PROGRESS"})).status_code == 200
    assert (await client.get(SUMMARY)).json() == {
        "total": 2, "demo_total": 0,
        "by_status": {"OPEN": 1, "IN_PROGRESS": 1, "PENDING_REVIEW": 0, "RESOLVED": 0, "CLOSED": 0},
    }


async def test_seed_is_idempotent_and_serves_no_evaluation_labels(workspace):
    engine, client = workspace
    assert seed_demo(engine) == 30
    tickets = (await client.get(TICKETS, params={"page_size": 100})).json()["items"]
    first = tickets[0]
    path = f"{TICKETS}/{first['id']}"
    assert all(ticket["is_demo"] and ticket["status"] == "OPEN" for ticket in tickets)
    assert all(ticket["category"] is None and ticket["priority"] is None for ticket in tickets)
    assert all("demo_key" not in ticket and "expected_category" not in ticket for ticket in tickets)
    assert (await client.get(f"{path}/history")).json()["items"][0]["actor"] == "demo-seed"
    changed = await client.patch(f"{path}/status", json={"status": "IN_PROGRESS"})
    assert changed.status_code == 200
    assert seed_demo(engine) == 0
    assert (await client.get(path)).json() == changed.json()
    assert len((await client.get(f"{path}/history")).json()["items"]) == 2
    summary = (await client.get(SUMMARY)).json()
    assert summary["total"] == summary["demo_total"] == 30
    assert summary["by_status"]["OPEN"] == 29
    assert summary["by_status"]["IN_PROGRESS"] == 1


def test_evaluation_labels_match_synthetic_keys_and_cover_categories():
    dataset = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    labels_file = DATA_FILE.parents[1] / "evaluation" / "ticket_labels.json"
    evaluation = json.loads(labels_file.read_text(encoding="utf-8"))
    assert dataset["dataset_version"] == evaluation["dataset_version"]
    assert {record["key"] for record in dataset["tickets"]} == set(evaluation["labels"])
    assert all(set(record) == {"key", "subject", "description"} for record in dataset["tickets"])
    assert Counter(Category(row["expected_category"]) for row in evaluation["labels"].values()) == {
        category: 5 for category in Category
    }
    assert {Priority(row["expected_priority"]) for row in evaluation["labels"].values()} == set(Priority)


@pytest.mark.parametrize("operation", ["create", "edit", "status"])
async def test_history_insert_failure_rolls_back_ticket_transaction(workspace, operation):
    engine, client = workspace
    ticket = await add_ticket(client) if operation != "create" else None
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TRIGGER block_history BEFORE INSERT ON ticket_history "
            "BEGIN SELECT RAISE(ABORT, 'History blocked by test'); END"
        )
    if operation == "create":
        response = await client.post(TICKETS, json=PAYLOAD)
    elif operation == "edit":
        response = await client.patch(f"{TICKETS}/{ticket['id']}", json={"subject": "Attempted update"})
    else:
        response = await client.patch(f"{TICKETS}/{ticket['id']}/status", json={"status": "IN_PROGRESS"})

    assert response.status_code == 500 and response.json() == {"detail": "Database operation failed"}
    assert (await client.get("/api/health")).json() == {"status": "ok", "service": "resolveai"}
    if ticket is None:
        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(Ticket)) == 0
            assert session.scalar(select(func.count()).select_from(TicketHistory)) == 0
    else:
        path = f"{TICKETS}/{ticket['id']}"
        assert (await client.get(path)).json() == ticket
        assert len((await client.get(f"{path}/history")).json()["items"]) == 1


async def test_concurrent_state_change_has_only_one_success(workspace):
    _, client = workspace
    ticket = await add_ticket(client)
    path = f"{TICKETS}/{ticket['id']}"
    responses = await asyncio.gather(*(
        client.patch(f"{path}/status", json={"status": "IN_PROGRESS"}) for _ in range(2)
    ))
    assert sorted(response.status_code for response in responses) == [200, 409]
    assert len((await client.get(f"{path}/history")).json()["items"]) == 2


async def test_ticket_and_history_survive_app_restart(tmp_path: Path):
    path = tmp_path / "restart.sqlite3"
    async with running_app(path) as (_, first):
        ticket = await add_ticket(first)
        route = f"{TICKETS}/{ticket['id']}"
        changed = await first.patch(f"{route}/status", json={"status": "IN_PROGRESS"})
        assert changed.status_code == 200
        history = (await first.get(f"{route}/history")).json()

    async with running_app(path) as (_, second):
        assert (await second.get(route)).json() == changed.json()
        assert (await second.get(f"{route}/history")).json() == history
        assert (await second.get(SUMMARY)).json()["by_status"]["IN_PROGRESS"] == 1
