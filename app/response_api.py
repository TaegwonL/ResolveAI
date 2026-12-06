import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.classification_api import content_revision
from app.classifiers import ClassificationError, matches
from app.database import write_transaction
from app.knowledge_api import Knowledge, latest_analysis, retrieve_ticket
from app.knowledge_documents import active_documents, digest, document_revision
from app.knowledge_schemas import RetrievalMethod, RetrievalOptions, SearchResult
from app.llm_provider import configured_provider
from app.models import (HistoryAction, KnowledgeChunk, KnowledgeDocument, ResponseRevision, ResponseStatus,
                        Ticket, TicketHistory, TicketResponse, TicketRetrieval)
from app.response_generation import (UNTRUSTED_INSTRUCTIONS, DemoResponseGenerator, DraftContext, DraftProvider,
                                     LLMResponseGenerator, escalate, make_citations, needs_specialist_review)
from app.response_schemas import (ApproveDraft, DraftRead, DraftSnapshot, EditDraft, EvidenceStatus, GenerateDraft,
                                  RegenerateDraft, RejectDraft, ResponseCounts, VersionRequest)
from app.schemas import TicketCreate
from app.tickets import DatabaseSession, TicketID, get_ticket_or_404
from app.ticket_service import require_bundled_ticket, reserve_ticket_operation


router = APIRouter(prefix="/api", tags=["Response Workspace"])
OPERATOR = "Demo Operator"
ROOT = Path(__file__).resolve().parents[1]
EDITABLE = {ResponseStatus.DRAFT, ResponseStatus.PENDING_REVIEW}


def find_response(session: Session, ticket_id: int, response_id: int) -> TicketResponse:
    row = session.get(TicketResponse, response_id, populate_existing=True)
    if row is None or row.ticket_id != ticket_id:
        raise HTTPException(404, "Response not found")
    return row


def find_retrieval(session: Session, ticket_id: int, retrieval_id: int) -> TicketRetrieval:
    row = session.get(TicketRetrieval, retrieval_id)
    if row is None or row.ticket_id != ticket_id:
        raise HTTPException(404, "Retrieval result not found for the ticket")
    return row


def check_version(row: TicketResponse, expected: int):
    if row.version != expected:
        raise HTTPException(409, "Response changed. Refresh before submitting this action.")


def evidence_is_current(session: Session, retrieval: TicketRetrieval, docs: list[KnowledgeDocument]) -> bool:
    return (retrieval.content_revision == content_revision(session, retrieval.ticket_id)
            and retrieval.corpus_revision == document_revision(docs))


def validated_search(session: Session, retrieval: TicketRetrieval, docs: list[KnowledgeDocument]) -> SearchResult:
    search = SearchResult.model_validate(retrieval.result)
    active = {doc.id: doc for doc in docs}
    for evidence in search.results:
        chunk = session.get(KnowledgeChunk, evidence.chunk_id)
        doc = active.get(chunk.document_pk) if chunk else None
        if (doc is None or evidence.document_id != doc.document_id or evidence.version != doc.version
                or evidence.title != doc.title or evidence.section_id != chunk.section_id
                or evidence.section_heading != chunk.section_heading or evidence.excerpt != chunk.excerpt
                or evidence.excerpt != doc.source[chunk.start:chunk.end]
                or not any(section["section_id"] == chunk.section_id and evidence.excerpt in section["text"]
                           for section in doc.sections)):
            raise HTTPException(409, "A retrieved citation does not match its current policy source")
    return search


def classification_for(session: Session, ticket: Ticket) -> tuple[dict, int | None]:
    analysis = latest_analysis(session, ticket.id)
    classification = {}
    if analysis is not None:
        classification["requires_human_review"] = analysis.requires_human_review
        if analysis.content_revision == content_revision(session, ticket.id):
            classification.update(category=analysis.category.value, priority=analysis.priority.value,
                                  sentiment=analysis.sentiment.value)
        elif analysis.priority.value == "CRITICAL":
            classification["priority"] = "CRITICAL"
    if ticket.category is not None:
        classification["confirmed_category"] = ticket.category.value
    return classification, analysis.id if analysis else None


def context_for(session: Session, ticket: Ticket, search: SearchResult) -> tuple[DraftContext, int | None]:
    classification, analysis_id = classification_for(session, ticket)
    return DraftContext(TicketCreate(subject=ticket.subject, description=ticket.description), search,
                        classification, ticket.priority), analysis_id


@router.get("/tickets/{ticket_id}/response-review")
def read_response_review(ticket_id: TicketID, session: DatabaseSession) -> dict[str, bool]:
    ticket = get_ticket_or_404(session, ticket_id)
    classification, _ = classification_for(session, ticket)
    escalation = needs_specialist_review(TicketCreate(subject=ticket.subject, description=ticket.description),
                                         ticket.priority, classification.get("priority"))
    return {"escalation_required": escalation,
            "requires_human_review": escalation or bool(classification.get("requires_human_review"))}


def require_bundled_sources(session: Session, search: SearchResult):
    folder = ROOT / "data" / "knowledge"
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    allowed = {item[0] for item in manifest["documents"] if item[-1] == "ACTIVE"}
    docs = {doc.document_id: doc for doc in active_documents(session)}
    for item in search.results:
        if item.document_id not in allowed or item.version != manifest["version"]:
            raise HTTPException(422, "Cloud drafts require the unchanged bundled synthetic policy corpus")
        source = (folder / f"{item.document_id}.md").read_text(encoding="utf-8")
        if docs[item.document_id].content_hash != digest(source.strip()):
            raise HTTPException(422, "Cloud drafts require the unchanged bundled synthetic policy corpus")


def current_snapshot(session: Session, row: TicketResponse) -> DraftSnapshot:
    revision = session.get(ResponseRevision, (row.id, row.current_revision))
    return DraftSnapshot.model_validate(revision.snapshot)


def add_event(session: Session, row: TicketResponse, action: HistoryAction, **attributes: str):
    session.add(TicketHistory(ticket_id=row.ticket_id, action=action, actor=OPERATOR, created_at=datetime.now(UTC),
                              new_value={"response_id": str(row.id), "revision": str(row.current_revision), **attributes}))


def add_revision(session: Session, row: TicketResponse, snapshot: DraftSnapshot, actor: str):
    session.add(ResponseRevision(response_id=row.id, revision=row.current_revision,
                                 snapshot=snapshot.model_dump(mode="json"), actor=actor, created_at=datetime.now(UTC)))


CLAIM_AMOUNTS = re.compile(r"[$€£]\s*\d[\d,.]*|\b(?:\d+(?:\.\d+)?|one|two|three|four|five|six|seven|eight|nine|ten|"
                           r"eleven|twelve|thirty|forty|forty-eight)\s*(?:(?:calendar|business)\s+)?"
                           r"(?:days?|hours?|weeks?|months?|years?|percent|dollars?|usd)\b|\b\d{4}-\d{2}-\d{2}\b", re.I)
PROMISE = re.compile(r"\b(?:guarantee\w*|(?:we|your bank) (?:have|already) (?:approved|refunded|shipped|checked)|"
                     r"(?:we|your bank) will (?:refund|credit|reimburse|ship|deliver|confirm)|"
                     r"(?:you are|you're) (?:definitely )?entitled|will arrive (?:by|tomorrow)|compensation of)\b", re.I)


def content_blockers(snapshot: DraftSnapshot) -> list[str]:
    if snapshot.evidence_status != EvidenceStatus.SUFFICIENT:
        return ["Full policy coverage is required for approval. Use the clarification guidance and search again."]
    references = set(re.findall(r"\[(\d+)\]", snapshot.response_text))
    if references != {str(number) for number in range(1, len(snapshot.citations) + 1)}:
        return ["Keep all source markers attached to the policy claims before review."]
    remaining = snapshot.response_text
    for citation in snapshot.citations:
        remaining = remaining.replace(citation.exact_excerpt, "")
    if matches(UNTRUSTED_INSTRUCTIONS, remaining) or re.search(r"<\s*/?\s*[a-zA-Z][^>]*>", remaining):
        return ["Remove executable markup or instruction-like text before approval."]
    known = {re.sub(r"\s+", " ", value.lower()).strip()
             for citation in snapshot.citations for value in CLAIM_AMOUNTS.findall(citation.exact_excerpt)}
    additional = {re.sub(r"\s+", " ", value.lower()).strip() for value in CLAIM_AMOUNTS.findall(remaining)}
    if PROMISE.search(remaining) or additional - known:
        return ["The draft adds an unsupported promise, amount, or time. Check the cited policy."]
    return []


def serialize(session: Session, row: TicketResponse) -> DraftRead:
    snapshot = current_snapshot(session, row)
    retrieval = find_retrieval(session, row.ticket_id, row.retrieval_id)
    docs = active_documents(session)
    stale = not evidence_is_current(session, retrieval, docs)
    validity = "STALE" if stale else "NOT_APPLICABLE"
    blockers = content_blockers(snapshot)
    if stale:
        blockers.insert(0, "The ticket or active policies changed. Generate a new response.")
    else:
        try:
            search = validated_search(session, retrieval, docs)
            canonical = make_citations(snapshot.citations, search.results)
            if snapshot.citations != canonical:
                raise ClassificationError("Stored citation metadata does not match its source", 502)
            if canonical:
                validity = "VALID"
        except (HTTPException, ClassificationError):
            validity = "INVALID"
            blockers.insert(0, "The stored citations are invalid. Generate a new response.")
    ticket = get_ticket_or_404(session, row.ticket_id)
    context, _ = context_for(session, ticket, SearchResult.model_validate(retrieval.result))
    escalated = snapshot.escalation_required or escalate(context)
    review = snapshot.requires_human_review or escalated or bool(context.classification.get("requires_human_review"))
    return DraftRead(**snapshot.model_dump(exclude={"requires_human_review", "escalation_required"}),
                     requires_human_review=review, escalation_required=escalated, id=row.id, ticket_id=row.ticket_id,
                     retrieval_id=row.retrieval_id, classification_id=row.classification_id, predecessor_id=row.predecessor_id,
                     status=row.status, revision=row.current_revision, version=row.version, created_at=row.created_at,
                     approved_at=row.approved_at, review_actor=row.review_actor, review_note=row.review_note,
                     is_stale=stale, citation_validity=validity, approval_blockers=blockers)


def generate(session: Session, request: Request, knowledge: Knowledge, ticket_id: int, data: GenerateDraft,
             predecessor_id: int | None = None, expected: int | None = None) -> DraftRead:
    provider: DraftProvider | None = None
    injected = request.app.state.draft_provider
    with session.begin():
        get_ticket_or_404(session, ticket_id)
        if predecessor_id is not None:
            predecessor = find_response(session, ticket_id, predecessor_id)
            check_version(predecessor, expected)
            if predecessor.status == ResponseStatus.SUPERSEDED:
                raise HTTPException(409, "A superseded response cannot be regenerated")

    if data.method == "LLM":
        try:
            provider = injected if injected is not None else configured_provider()
        except ClassificationError as error:
            raise HTTPException(error.status_code, str(error)) from None
        if injected is None:
            with session.begin():
                require_bundled_ticket(get_ticket_or_404(session, ticket_id))
    retrieval_id = data.retrieval_id
    if retrieval_id is None:
        retrieval_id = retrieve_ticket(ticket_id, session, knowledge, RetrievalOptions(
            method=data.retrieval_method or RetrievalMethod.KEYWORD, top_k=data.top_k)).id
    with session.begin():
        ticket = get_ticket_or_404(session, ticket_id)
        retrieval = find_retrieval(session, ticket_id, retrieval_id)
        docs = active_documents(session)
        if not evidence_is_current(session, retrieval, docs):
            raise HTTPException(409, "Retrieval result is outdated. Run policy search again.")
        search = validated_search(session, retrieval, docs)
        if data.retrieval_method is not None and data.retrieval_method != search.method:
            raise HTTPException(422, "Requested search method does not match the saved retrieval")
        classification, classification_id = context_for(session, ticket, search)
        if provider is not None and injected is None:
            require_bundled_ticket(ticket)
            require_bundled_sources(session, search)
        latest = session.scalar(select(func.max(TicketResponse.id)).where(TicketResponse.ticket_id == ticket_id))
    try:
        generator = LLMResponseGenerator(provider) if provider is not None else DemoResponseGenerator()
        snapshot = generator.generate(classification)
    except ClassificationError as error:
        raise HTTPException(error.status_code, str(error)) from None

    with write_transaction(session):
        docs = active_documents(session)
        if not evidence_is_current(session, retrieval, docs):
            raise HTTPException(409, "The ticket or policies changed while generating. Run policy search again.")
        if session.scalar(select(func.max(TicketResponse.id)).where(TicketResponse.ticket_id == ticket_id)) != latest:
            raise HTTPException(409, "Another draft was created. Refresh before generating again.")
        if predecessor_id is not None:
            predecessor = find_response(session, ticket_id, predecessor_id)
            check_version(predecessor, expected)
            predecessor.version += 1
            if predecessor.status in EDITABLE:
                predecessor.status = ResponseStatus.SUPERSEDED
                add_event(session, predecessor, HistoryAction.RESPONSE_SUPERSEDED, reason="regenerated")
        validated_search(session, retrieval, docs)
        row = TicketResponse(ticket_id=ticket_id, retrieval_id=retrieval.id, classification_id=classification_id,
                             predecessor_id=predecessor_id, status=ResponseStatus.DRAFT, current_revision=1, version=1,
                             created_at=datetime.now(UTC))
        session.add(row)
        session.flush()
        add_revision(session, row, snapshot, actor=snapshot.generation_method)
        add_event(session, row, HistoryAction.RESPONSE_GENERATED, method=snapshot.generation_method)
    return serialize(session, row)


@router.post("/tickets/{ticket_id}/responses", status_code=201)
def create_response(ticket_id: TicketID, request: Request, session: DatabaseSession, knowledge: Knowledge,
                    data: GenerateDraft = GenerateDraft()) -> DraftRead:
    with reserve_ticket_operation(session, ticket_id, "Draft generation"):
        return generate(session, request, knowledge, ticket_id, data)


@router.get("/tickets/{ticket_id}/responses")
def list_responses(ticket_id: TicketID, session: DatabaseSession,
                   page: Annotated[int, Query(ge=1, le=1_000_000)] = 1) -> list[DraftRead]:
    get_ticket_or_404(session, ticket_id)
    rows = session.scalars(select(TicketResponse).where(TicketResponse.ticket_id == ticket_id)
                           .order_by(TicketResponse.id.desc()).limit(20).offset((page - 1) * 20))
    return [serialize(session, row) for row in rows]


@router.get("/tickets/{ticket_id}/responses/{response_id}")
def read_response(ticket_id: TicketID, response_id: TicketID, session: DatabaseSession) -> DraftRead:
    return serialize(session, find_response(session, ticket_id, response_id))


@router.patch("/tickets/{ticket_id}/responses/{response_id}")
def edit_response(ticket_id: TicketID, response_id: TicketID, data: EditDraft, session: DatabaseSession) -> DraftRead:
    with write_transaction(session):
        row = find_response(session, ticket_id, response_id)
        check_version(row, data.expected_version)
        if row.status not in EDITABLE:
            raise HTTPException(409, "Generate a new version before changing this response")
        snapshot = current_snapshot(session, row)
        if snapshot.response_text != data.response_text:
            row.status = ResponseStatus.DRAFT
            row.version += 1
            row.current_revision += 1
            snapshot.response_text = data.response_text
            snapshot.requires_human_review = True
            add_revision(session, row, snapshot, OPERATOR)
            add_event(session, row, HistoryAction.RESPONSE_EDITED)
    return serialize(session, row)


@router.post("/tickets/{ticket_id}/responses/{response_id}/regenerate", status_code=201)
def regenerate_response(ticket_id: TicketID, response_id: TicketID, request: Request, data: RegenerateDraft,
                        session: DatabaseSession, knowledge: Knowledge) -> DraftRead:
    with reserve_ticket_operation(session, ticket_id, "Draft generation"):
        return generate(session, request, knowledge, ticket_id, data, predecessor_id=response_id, expected=data.expected_version)


@router.post("/tickets/{ticket_id}/responses/{response_id}/review")
def submit_response(ticket_id: TicketID, response_id: TicketID, data: VersionRequest, session: DatabaseSession) -> DraftRead:
    with write_transaction(session):
        row = find_response(session, ticket_id, response_id)
        check_version(row, data.expected_version)
        if row.status != ResponseStatus.DRAFT:
            raise HTTPException(409, "Only a draft can be submitted for review")
        report = serialize(session, row)
        if report.approval_blockers:
            raise HTTPException(409, report.approval_blockers[0])
        row.status = ResponseStatus.PENDING_REVIEW
        row.version += 1
        add_event(session, row, HistoryAction.RESPONSE_SUBMITTED)
    return serialize(session, row)


@router.post("/tickets/{ticket_id}/responses/{response_id}/approve")
def approve_response(ticket_id: TicketID, response_id: TicketID, data: ApproveDraft, session: DatabaseSession) -> DraftRead:
    with write_transaction(session):
        row = find_response(session, ticket_id, response_id)
        check_version(row, data.expected_version)
        if row.status != ResponseStatus.PENDING_REVIEW:
            raise HTTPException(409, "Only a response pending review can be approved")
        report = serialize(session, row)
        if report.approval_blockers:
            raise HTTPException(409, report.approval_blockers[0])
        if report.escalation_required and not data.escalation_acknowledged:
            raise HTTPException(409, "Acknowledge the escalation requirement before approval")
        previous = session.scalar(select(TicketResponse).where(TicketResponse.ticket_id == ticket_id,
                                                               TicketResponse.status == ResponseStatus.APPROVED))
        if previous is not None:
            previous.status = ResponseStatus.SUPERSEDED
            previous.version += 1
            add_event(session, previous, HistoryAction.RESPONSE_SUPERSEDED, replacement_id=str(row.id))
            session.flush()
        row.status = ResponseStatus.APPROVED
        row.version += 1
        row.review_actor = OPERATOR
        row.approved_at = datetime.now(UTC)
        add_event(session, row, HistoryAction.RESPONSE_APPROVED,
                  sources_and_claims_reviewed="true", escalation_acknowledged=str(data.escalation_acknowledged).lower())
    return serialize(session, row)


@router.post("/tickets/{ticket_id}/responses/{response_id}/reject")
def reject_response(ticket_id: TicketID, response_id: TicketID, data: RejectDraft, session: DatabaseSession) -> DraftRead:
    with write_transaction(session):
        row = find_response(session, ticket_id, response_id)
        check_version(row, data.expected_version)
        if row.status not in EDITABLE:
            raise HTTPException(409, "Only a draft or response pending review can be rejected")
        row.status = ResponseStatus.REJECTED
        row.version += 1
        row.review_actor = OPERATOR
        row.review_note = data.reason
        add_event(session, row, HistoryAction.RESPONSE_REJECTED, reason=data.reason)
    return serialize(session, row)


@router.get("/tickets/{ticket_id}/responses/{response_id}/history")
def response_history(ticket_id: TicketID, response_id: TicketID, session: DatabaseSession) -> dict:
    row = find_response(session, ticket_id, response_id)
    revisions = session.scalars(select(ResponseRevision).where(ResponseRevision.response_id == row.id)
                                .order_by(ResponseRevision.revision))
    events = session.scalars(select(TicketHistory).where(TicketHistory.ticket_id == row.ticket_id,
                             func.json_extract(TicketHistory.new_value, "$.response_id") == str(row.id))
                             .order_by(TicketHistory.id))
    return {"revisions": [{"revision": item.revision, "actor": item.actor, "created_at": item.created_at,
                           "snapshot": item.snapshot} for item in revisions],
            "events": [{"action": item.action, "actor": item.actor, "created_at": item.created_at,
                        "details": item.new_value} for item in events]}


@router.get("/dashboard/responses")
def response_counts(session: DatabaseSession) -> ResponseCounts:
    counts = dict.fromkeys(ResponseStatus, 0)
    counts.update(session.execute(select(TicketResponse.status, func.count()).group_by(TicketResponse.status)).all())
    return ResponseCounts(total=sum(counts.values()), by_status=counts)
