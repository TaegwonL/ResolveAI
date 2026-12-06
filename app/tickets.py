from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.database import get_session, write_transaction
from app.models import STATUS_TRANSITIONS, HistoryAction, Ticket, TicketHistory, TicketStatus
from app.schemas import (
    ApiError,
    DashboardSummary,
    HistoryRead,
    StatusUpdate,
    TicketCreate,
    TicketPage,
    TicketQuery,
    TicketRead,
    TicketTimeline,
    TicketUpdate,
)
from app.ticket_service import create_ticket_record, record_update


router = APIRouter(prefix="/api", responses={422: {"model": ApiError}, 503: {"model": ApiError}})
DatabaseSession = Annotated[Session, Depends(get_session)]
TicketID = Annotated[int, Path(ge=1, le=2**63 - 1)]
NOT_FOUND = {404: {"model": ApiError}}


def get_ticket_or_404(session: Session, ticket_id: int) -> Ticket:
    ticket = session.get(Ticket, ticket_id)
    if ticket is None:
        raise HTTPException(404, "Ticket not found")
    return ticket


@router.post("/tickets", response_model=TicketRead, status_code=201, tags=["Tickets"])
def create_ticket(data: TicketCreate, session: DatabaseSession) -> Ticket:
    with write_transaction(session):
        ticket = create_ticket_record(session, data)
    return ticket


@router.get("/tickets", tags=["Tickets"])
def list_tickets(query: Annotated[TicketQuery, Query()], session: DatabaseSession) -> TicketPage:
    filters = []
    if query.q:
        filters.append(or_(
            Ticket.subject.icontains(query.q, autoescape=True),
            Ticket.description.icontains(query.q, autoescape=True),
        ))
    if query.category is not None:
        filters.append(Ticket.category == query.category)
    if query.priority is not None:
        filters.append(Ticket.priority == query.priority)
    if query.status is not None:
        filters.append(Ticket.status == query.status)

    if query.sort == "asc":
        ordering = (Ticket.created_at.asc(), Ticket.id.asc())
    else:
        ordering = (Ticket.created_at.desc(), Ticket.id.desc())

    total = session.scalar(select(func.count()).select_from(Ticket).where(*filters))
    tickets = session.scalars(
        select(Ticket).where(*filters).order_by(*ordering)
        .offset((query.page - 1) * query.page_size).limit(query.page_size)
    )
    return TicketPage(
        items=[TicketRead.model_validate(ticket) for ticket in tickets],
        page=query.page,
        page_size=query.page_size,
        total=total,
    )


@router.get("/tickets/{ticket_id}", response_model=TicketRead, tags=["Tickets"], responses=NOT_FOUND)
def read_ticket(ticket_id: TicketID, session: DatabaseSession) -> Ticket:
    return get_ticket_or_404(session, ticket_id)


@router.patch("/tickets/{ticket_id}", response_model=TicketRead, tags=["Tickets"], responses=NOT_FOUND)
def update_ticket(ticket_id: TicketID, data: TicketUpdate, session: DatabaseSession) -> Ticket:
    with write_transaction(session):
        ticket = get_ticket_or_404(session, ticket_id)
        before = {}
        after = {}
        for field, value in data.model_dump(exclude_unset=True).items():
            old_value = getattr(ticket, field)
            if value != old_value:
                before[field] = old_value
                after[field] = value
                setattr(ticket, field, value)
        if after:
            record_update(session, ticket, HistoryAction.UPDATED, before, after)
    return ticket


@router.patch(
    "/tickets/{ticket_id}/status",
    response_model=TicketRead,
    tags=["Tickets"],
    responses={**NOT_FOUND, 409: {"model": ApiError}},
)
def update_status(ticket_id: TicketID, data: StatusUpdate, session: DatabaseSession) -> Ticket:
    with write_transaction(session):
        ticket = get_ticket_or_404(session, ticket_id)
        previous = ticket.status
        if data.status not in STATUS_TRANSITIONS[previous]:
            raise HTTPException(409, f"Cannot change status from {previous} to {data.status}")
        ticket.status = data.status
        record_update(session, ticket, HistoryAction.STATUS_CHANGED,
                      {"status": previous}, {"status": ticket.status})
    return ticket


@router.get("/tickets/{ticket_id}/history", tags=["Tickets"], responses=NOT_FOUND)
def get_history(ticket_id: TicketID, session: DatabaseSession) -> TicketTimeline:
    get_ticket_or_404(session, ticket_id)
    entries = session.scalars(
        select(TicketHistory).where(TicketHistory.ticket_id == ticket_id)
        .order_by(TicketHistory.created_at, TicketHistory.id)
    )
    return TicketTimeline(ticket_id=ticket_id, items=[HistoryRead.model_validate(entry) for entry in entries])


@router.get("/dashboard/summary", tags=["Dashboard"])
def get_dashboard_summary(session: DatabaseSession) -> DashboardSummary:
    rows = session.execute(
        select(Ticket.status, func.count(), func.count(Ticket.demo_key)).group_by(Ticket.status)
    )
    counts = dict.fromkeys(TicketStatus, 0)
    demo_total = 0
    for status, count, demo_count in rows:
        counts[status] = count
        demo_total += demo_count
    return DashboardSummary(total=sum(counts.values()), demo_total=demo_total, by_status=counts)
