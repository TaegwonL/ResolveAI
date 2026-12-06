import os
import re

from fastapi import APIRouter, Request
from sqlalchemy import case, func, or_, select

from app.classifiers import ClassificationError
from app.knowledge_documents import active_documents
from app.llm_provider import configured_provider, setting
from app.models import (Category, Priority, ResponseRevision, ResponseStatus, Ticket,
                        TicketClassification, TicketHistory, TicketResponse, TicketRetrieval, TicketStatus)
from app.response_api import response_counts
from app.tickets import DatabaseSession, get_dashboard_summary


router = APIRouter(prefix="/api/workspace", tags=["Workspace"])


def distribution(session, column, values):
    counts = dict.fromkeys(values, 0)
    counts.update(session.execute(select(column, func.count()).group_by(column).where(column.is_not(None))).all())
    counts["UNASSIGNED"] = session.scalar(select(func.count()).select_from(Ticket).where(column.is_(None)))
    return counts


def ticket_link(ticket):
    return {"id": ticket.id, "subject": ticket.subject, "priority": ticket.priority,
            "status": ticket.status, "created_at": ticket.created_at, "is_demo": ticket.is_demo}


@router.get("/dashboard")
def dashboard(session: DatabaseSession) -> dict:
    tickets = get_dashboard_summary(session)
    responses = response_counts(session)
    pending_response = select(TicketResponse.id).where(
        TicketResponse.ticket_id == Ticket.id, TicketResponse.status == ResponseStatus.PENDING_REVIEW
    ).exists()
    awaiting_review = or_(Ticket.status == TicketStatus.PENDING_REVIEW, pending_response)
    active_priority = (Ticket.priority.in_([Priority.HIGH, Priority.URGENT]),
                       Ticket.status.not_in([TicketStatus.CLOSED, TicketStatus.RESOLVED]))
    ordering = (Ticket.updated_at.desc(), Ticket.id.desc())
    priority_queue = session.scalars(select(Ticket).where(*active_priority)
                                     .order_by(case((Ticket.priority == Priority.URGENT, 0), else_=1), *ordering).limit(6))
    review_queue = session.scalars(select(Ticket).where(awaiting_review).order_by(*ordering).limit(8))
    activity = session.execute(select(TicketHistory, Ticket.subject).join(Ticket, Ticket.id == TicketHistory.ticket_id)
                               .order_by(TicketHistory.created_at.desc(), TicketHistory.id.desc()).limit(7))
    latency_columns = {
        "classification": TicketClassification.processing_time_ms,
        "retrieval": TicketRetrieval.result["retrieval_time_ms"].as_float(),
        "generation": ResponseRevision.snapshot["processing_time_ms"].as_float(),
    }
    timings = {}
    for name, column in latency_columns.items():
        query = select(func.count(column), func.avg(column))
        if name == "generation":
            query = query.where(ResponseRevision.revision == 1)
        count, mean = session.execute(query).one()
        timings[name] = {"samples": count, "mean_ms": mean}

    return {
        "tickets": tickets.model_dump(), "responses": responses.model_dump(),
        "high_priority": session.scalar(select(func.count()).select_from(Ticket).where(*active_priority)),
        "awaiting_review": session.scalar(select(func.count()).select_from(Ticket).where(awaiting_review)),
        "active_documents": len(active_documents(session)),
        "by_category": distribution(session, Ticket.category, Category),
        "by_priority": distribution(session, Ticket.priority, Priority),
        "priority_inbox": [ticket_link(ticket) for ticket in priority_queue],
        "review_queue": [ticket_link(ticket) for ticket in review_queue],
        "recent_activity": [{"ticket_id": entry.ticket_id, "subject": subject, "action": entry.action,
                             "created_at": entry.created_at} for entry, subject in activity],
        "recorded_latency": timings,
    }


@router.get("/settings")
def settings(request: Request) -> dict:
    key = setting("API_KEY", os.getenv("OPENAI_API_KEY", ""))
    model = setting("MODEL")
    enabled = setting("ENABLED").lower() == "true"
    configured = False
    if enabled:
        try:
            configured_provider()
        except ClassificationError:
            pass
        else:
            configured = True
    safe_model = (re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,119}", model)
                  and not model.lower().startswith(("sk-", "sess-"))
                  and not any(secret and secret in model for secret in
                              (key, *(os.getenv(name) for name in
                                      ("OPENAI_API_KEY", "RESOLVEAI_LLM_API_KEY", "LLM_API_KEY")))))
    return {"version": request.app.version, "mode": "DEMO", "live_configured": configured,
            "live_enabled": enabled, "key_present": bool(key), "model": model if safe_model else None,
            "classification": "Rule-based", "retrieval": "Keyword", "generation": "Demo template"}
