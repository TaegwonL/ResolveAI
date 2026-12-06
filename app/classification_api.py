from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.classification_schemas import (
    ApplyClassification,
    ClassificationHistory,
    ClassificationRead,
    ClassificationResult,
    ClassifyRequest,
)
from app.classifiers import ClassificationError, Classifier, LLMClassifier, RuleBasedClassifier
from app.database import write_transaction
from app.llm_provider import configured_provider
from app.models import (
    ClassificationMethod,
    ClassificationPriority,
    HistoryAction,
    Priority,
    Ticket,
    TicketClassification,
    TicketHistory,
)
from app.schemas import ApiError, TicketCreate, TicketRead
from app.security_review import apply_security_review
from app.ticket_service import record_update, require_bundled_ticket, reserve_ticket_operation
from app.tickets import DatabaseSession, TicketID, get_ticket_or_404


router = APIRouter(prefix="/api/tickets", tags=["Classification"], responses={
    code: {"model": ApiError} for code in (404, 409, 422, 502, 503, 504)
})
def content_revision(session: Session, ticket_id: int) -> int:
    revision = session.scalar(select(func.max(TicketHistory.id)).where(
        TicketHistory.ticket_id == ticket_id,
        TicketHistory.action == HistoryAction.UPDATED,
        or_(func.json_type(TicketHistory.new_value, "$.subject").is_not(None),
            func.json_type(TicketHistory.new_value, "$.description").is_not(None)),
    ))
    return revision or 0


def classification_id(session: Session, ticket_id: int) -> int | None:
    return session.scalar(select(func.max(TicketClassification.id)).where(TicketClassification.ticket_id == ticket_id))


def serialize(record: TicketClassification, revision: int) -> ClassificationRead:
    result = ClassificationResult.model_validate(record, from_attributes=True)
    return ClassificationRead(
        **result.model_dump(), id=record.id, ticket_id=record.ticket_id,
        is_stale=record.content_revision != revision,
    )


@router.post("/{ticket_id}/classify", status_code=201)
def classify_ticket(ticket_id: TicketID, request: Request, session: DatabaseSession,
                    data: ClassifyRequest = ClassifyRequest()) -> ClassificationRead:
    with reserve_ticket_operation(session, ticket_id, "Analysis"):
        with session.begin():
            ticket = get_ticket_or_404(session, ticket_id)
            original = TicketCreate(subject=ticket.subject, description=ticket.description)
            revision = content_revision(session, ticket_id)
            previous_analysis = classification_id(session, ticket_id)

        # Release the read transaction before waiting for the classifier. Check revision again under the write lock.
        try:
            classifier: Classifier = RuleBasedClassifier()
            if data.method == ClassificationMethod.LLM:
                injected = request.app.state.llm_provider
                provider = injected or configured_provider()
                if injected is None:
                    require_bundled_ticket(ticket)
                classifier = LLMClassifier(provider)
            result = apply_security_review(classifier.classify(original), f"{original.subject}\n{original.description}")
        except ClassificationError as error:
            raise HTTPException(error.status_code, str(error)) from None

        with write_transaction(session):
            session.refresh(ticket)
            if (content_revision(session, ticket_id) != revision
                    or (ticket.subject, ticket.description) != (original.subject, original.description)):
                raise HTTPException(409, "Ticket text changed during analysis. Analyze it again.")
            if classification_id(session, ticket_id) != previous_analysis:
                raise HTTPException(409, "Another analysis already finished. Refresh the result.")
            record = TicketClassification(ticket_id=ticket_id, content_revision=revision, **result.model_dump())
            session.add(record)
            session.flush()
            session.add(TicketHistory(ticket_id=ticket_id, action=HistoryAction.CLASSIFIED,
                                      new_value={"classification_id": str(record.id), "method": result.classification_method},
                                      actor="classifier", created_at=result.classified_at))
        return serialize(record, revision)


@router.get("/{ticket_id}/classification")
def latest_classification(ticket_id: TicketID, session: DatabaseSession) -> ClassificationRead:
    get_ticket_or_404(session, ticket_id)
    record = session.scalar(select(TicketClassification).where(TicketClassification.ticket_id == ticket_id)
                            .order_by(TicketClassification.id.desc()).limit(1))
    if record is None:
        raise HTTPException(404, "Ticket has no classification")
    return serialize(record, content_revision(session, ticket_id))


@router.get("/{ticket_id}/classification/history")
def classification_history(ticket_id: TicketID, session: DatabaseSession,
                           page: Annotated[int, Query(ge=1, le=1_000_000)] = 1,
                           page_size: Annotated[int, Query(ge=1, le=100)] = 10) -> ClassificationHistory:
    get_ticket_or_404(session, ticket_id)
    revision = content_revision(session, ticket_id)
    where = TicketClassification.ticket_id == ticket_id
    total = session.scalar(select(func.count()).select_from(TicketClassification).where(where))
    records = session.scalars(select(TicketClassification).where(where).order_by(TicketClassification.id.desc())
                              .offset((page - 1) * page_size).limit(page_size))
    return ClassificationHistory(items=[serialize(record, revision) for record in records], page=page,
                                 page_size=page_size, total=total)


@router.post("/{ticket_id}/classification/{analysis_id}/apply", response_model=TicketRead)
def apply_classification(ticket_id: TicketID, analysis_id: TicketID, session: DatabaseSession,
                         data: ApplyClassification = ApplyClassification()) -> Ticket:
    with write_transaction(session):
        ticket = get_ticket_or_404(session, ticket_id)
        record = session.get(TicketClassification, analysis_id)
        if record is None or record.ticket_id != ticket_id:
            raise HTTPException(404, "Classification not found")
        if record.content_revision != content_revision(session, ticket_id):
            raise HTTPException(409, "Ticket text changed after analysis. Analyze it again.")
        if record.id != classification_id(session, ticket_id):
            raise HTTPException(409, "A newer analysis exists. Refresh the result.")
        if data.expected is not None and (ticket.category, ticket.priority) != (data.expected.category, data.expected.priority):
            raise HTTPException(409, "Confirmed labels changed. Refresh the ticket before applying.")

        suggested_priority = data.priority or record.priority
        if suggested_priority == ClassificationPriority.CRITICAL:
            suggested_priority = Priority.URGENT
        else:
            suggested_priority = Priority(suggested_priority.value)
        selected = {
            "category": data.category or ticket.category or record.category,
            "priority": suggested_priority if data.priority or ticket.priority is None else ticket.priority,
        }
        before = {name: getattr(ticket, name) for name in selected if getattr(ticket, name) != selected[name]}
        if before:
            after = {name: selected[name] for name in before}
            for name, value in after.items():
                setattr(ticket, name, value)
            record_update(session, ticket, HistoryAction.UPDATED, before, after)
    return ticket
