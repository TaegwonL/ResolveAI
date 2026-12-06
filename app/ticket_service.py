import json
from contextlib import contextmanager
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from threading import Lock

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import HistoryAction, Ticket, TicketHistory, TicketStatus
from app.schemas import TicketCreate


LOCAL_ACTOR = "local-operator"
DEMO_ACTOR = "demo-seed"
active_operations: set[tuple[str | None, int, str]] = set()
operation_lock = Lock()


@lru_cache(maxsize=1)
def bundled_tickets() -> dict[str, tuple[str, str]]:
    path = Path(__file__).resolve().parents[1] / "data" / "demo" / "tickets.json"
    return {item["key"]: (item["subject"], item["description"])
            for item in json.loads(path.read_text(encoding="utf-8"))["tickets"]}


def require_bundled_ticket(ticket: Ticket) -> None:
    if not ticket.demo_key or bundled_tickets().get(ticket.demo_key) != (ticket.subject, ticket.description):
        raise HTTPException(422, "Cloud analysis and drafts require an unchanged bundled synthetic ticket")


@contextmanager
def reserve_ticket_operation(session: Session, ticket_id: int, operation: str):
    key = (session.get_bind().url.database, ticket_id, operation)
    with operation_lock:
        if key in active_operations:
            raise HTTPException(409, f"{operation} is already in progress for this ticket")
        active_operations.add(key)
    try:
        yield
    finally:
        with operation_lock:
            active_operations.remove(key)


def create_ticket_record(session: Session, data: TicketCreate, *, demo_key: str | None = None) -> Ticket:
    timestamp = datetime.now(UTC)
    ticket = Ticket(
        subject=data.subject,
        description=data.description,
        status=TicketStatus.OPEN,
        created_at=timestamp,
        updated_at=timestamp,
        demo_key=demo_key,
    )
    session.add(ticket)
    session.flush()
    session.add(TicketHistory(
        ticket_id=ticket.id,
        action=HistoryAction.CREATED,
        new_value={"status": ticket.status},
        actor=DEMO_ACTOR if demo_key is not None else LOCAL_ACTOR,
        created_at=timestamp,
    ))
    return ticket


def record_update(
    session: Session,
    ticket: Ticket,
    action: HistoryAction,
    old_value: dict[str, str | None],
    new_value: dict[str, str | None],
) -> None:
    ticket.updated_at = datetime.now(UTC)
    session.add(TicketHistory(
        ticket_id=ticket.id,
        action=action,
        old_value=old_value,
        new_value=new_value,
        actor=LOCAL_ACTOR,
        created_at=ticket.updated_at,
    ))
