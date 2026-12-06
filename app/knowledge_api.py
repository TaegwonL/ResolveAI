from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.classification_api import content_revision
from app.classifiers import matches, risk_priority
from app.database import write_transaction
from app.knowledge_documents import (
    KnowledgeError, active_documents, document_revision, find_document, register_document,
)
from app.knowledge_schemas import (
    MAX_UPLOAD_BYTES, DocumentCreate, DocumentID, DocumentRead, DocumentStatusUpdate, DocumentSummary,
    DocumentVersion, KnowledgeSearch, RetrievalOptions, SearchResult, TicketRetrievalRead,
)
from app.models import HistoryAction, IndexStatus, KnowledgeDocument, TicketClassification, TicketHistory, TicketRetrieval
from app.retrieval import KnowledgeService, candidates_for
from app.security_review import suspected_account_compromise
from app.tickets import DatabaseSession, TicketID, get_ticket_or_404


router = APIRouter(prefix="/api", tags=["Knowledge Base"])
VersionQuery = Annotated[DocumentVersion | None, Query()]


async def knowledge_error(_request: Request, exc: KnowledgeError) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=exc.status_code)


def get_knowledge(request: Request) -> KnowledgeService:
    return request.app.state.knowledge


Knowledge = Annotated[KnowledgeService, Depends(get_knowledge)]


def summarize(row: KnowledgeDocument, active_ids: set[int]) -> DocumentSummary:
    return DocumentSummary.model_validate(row).model_copy(update={"is_current": row.id in active_ids})


def active_ids(session: Session) -> set[int]:
    return {row.id for row in active_documents(session)}


@router.get("/knowledge/documents")
def list_documents(session: DatabaseSession) -> list[DocumentSummary]:
    current = active_ids(session)
    rows = session.scalars(select(KnowledgeDocument).order_by(KnowledgeDocument.document_id,
                                                            KnowledgeDocument.version.desc()))
    return [summarize(row, current) for row in rows]


@router.get("/knowledge/documents/{document_id}")
def read_document(document_id: DocumentID, session: DatabaseSession, version: VersionQuery = None) -> DocumentRead:
    row = find_document(session, document_id, version)
    return DocumentRead.model_validate(row).model_copy(update={"is_current": row.id in active_ids(session)})


def save_document(session: Session, data: DocumentCreate, knowledge: KnowledgeService) -> DocumentSummary:
    with write_transaction(session):
        row = register_document(session, data, knowledge.chunks)
        return summarize(row, active_ids(session))


@router.post("/knowledge/documents", status_code=201, description="Register a UTF-8 .md or .txt file as JSON metadata and content.")
async def create_document(request: Request, session: DatabaseSession, knowledge: Knowledge) -> DocumentSummary:
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise KnowledgeError(415, "Send document metadata and UTF-8 content as application/json")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_UPLOAD_BYTES:
            raise KnowledgeError(413, "Upload request is too large")
        body.extend(chunk)
    try:
        data = DocumentCreate.model_validate_json(body)
    except ValidationError as error:
        issues = error.errors(include_input=False, include_url=False, include_context=False)
        if any(issue["loc"] == ("content",) and issue["type"] == "string_too_long" for issue in issues):
            raise KnowledgeError(413, "Document exceeds 64 KiB") from None
        raise RequestValidationError(issues) from None
    return await run_in_threadpool(save_document, session, data, knowledge)


@router.patch("/knowledge/documents/{document_id}/status")
def update_document_status(document_id: DocumentID, data: DocumentStatusUpdate, session: DatabaseSession,
                           version: VersionQuery = None) -> DocumentSummary:
    with write_transaction(session):
        row = find_document(session, document_id, version)
        row.status = data.status
        return summarize(row, active_ids(session))


@router.post("/knowledge/documents/{document_id}/index")
def index_document(document_id: DocumentID, session: DatabaseSession, knowledge: Knowledge,
                   version: VersionQuery = None) -> DocumentSummary:
    return summarize(knowledge.index(session, document_id, version), active_ids(session))


@router.post("/knowledge/search")
def search_knowledge(data: KnowledgeSearch, session: DatabaseSession, knowledge: Knowledge) -> SearchResult:
    with session.begin():
        if data.document_id is not None:
            find_document(session, data.document_id, None)
        candidates = candidates_for(session, active_documents(session))
    return knowledge.search(data.query, data, candidates)


@router.get("/knowledge/status")
def knowledge_status(session: DatabaseSession, knowledge: Knowledge) -> dict:
    with session.begin():
        documents = active_documents(session)
        indexed = [(document, candidates_for(session, [document])) for document in documents
                   if document.index_status == IndexStatus.INDEXED]
    healthy = knowledge.vector.health()
    indexed_documents = indexed_chunks = 0
    out_of_sync = []
    for document, chunks in indexed:
        try:
            matches_index = healthy and knowledge.consistent(document, chunks)
        except KnowledgeError:
            matches_index = False
            healthy = False
        if matches_index:
            indexed_documents += 1
            indexed_chunks += document.chunk_count
        else:
            out_of_sync.append(document.document_id)
    return {"keyword_available": True, "chroma_available": healthy, "embedding_available": knowledge.provider.available(),
            "embedding_model": knowledge.provider.name, "embedding_kind": knowledge.provider.kind,
            "active_documents": len(documents), "indexed_documents": indexed_documents, "indexed_chunks": indexed_chunks,
            "out_of_sync": out_of_sync}


def latest_analysis(session: Session, ticket_id: int) -> TicketClassification | None:
    return session.scalar(select(TicketClassification).where(TicketClassification.ticket_id == ticket_id)
                          .order_by(TicketClassification.id.desc()).limit(1))


def read_retrieval(row: TicketRetrieval, revision: int, corpus_revision: str, review: bool = False) -> TicketRetrievalRead:
    result = {**row.result, "requires_human_review": row.result["requires_human_review"] or review}
    return TicketRetrievalRead(**result, id=row.id, ticket_id=row.ticket_id, created_at=row.created_at,
                               is_stale=(row.content_revision != revision or row.corpus_revision != corpus_revision))


@router.post("/tickets/{ticket_id}/retrieve", status_code=201)
def retrieve_ticket(ticket_id: TicketID, session: DatabaseSession, knowledge: Knowledge,
                    data: RetrievalOptions = RetrievalOptions()) -> TicketRetrievalRead:
    with session.begin():
        ticket = get_ticket_or_404(session, ticket_id)
        text = f"{ticket.subject}\n{ticket.description}"
        revision = content_revision(session, ticket_id)
        documents = active_documents(session)
        corpus = document_revision(documents)
        candidates = candidates_for(session, documents)
        analysis = latest_analysis(session, ticket_id)
        hint = ticket.category or (analysis.category if analysis and analysis.content_revision == revision else None)
        review = bool((analysis and analysis.requires_human_review) or risk_priority(text)[0]
                      or suspected_account_compromise(text) or matches(
            r"\b(?:privacy|personal (?:data|information)|data deletion|financial harm|bank account|"
            r"unfamiliar (?:transaction|charge|debit)|another (?:customer|organization)'s (?:report|data|records))\b", text,
        ))
        if data.document_id is not None:
            find_document(session, data.document_id, None)
    result = knowledge.search(text, data, candidates, category_hint=hint, review=review)
    with write_transaction(session):
        if revision != content_revision(session, ticket_id) or corpus != document_revision(active_documents(session)):
            raise KnowledgeError(409, "The ticket or active policies changed during retrieval. Search again.")
        analysis = latest_analysis(session, ticket_id)
        if analysis and analysis.requires_human_review:
            result.requires_human_review = True
        row = TicketRetrieval(ticket_id=ticket_id, content_revision=revision, corpus_revision=corpus,
                              result=result.model_dump(mode="json"), created_at=datetime.now(UTC))
        session.add(row)
        session.flush()
        session.add(TicketHistory(ticket_id=ticket_id, action=HistoryAction.RETRIEVED, actor="knowledge-base",
                                  new_value={"retrieval_id": str(row.id), "method": data.method.value},
                                  created_at=row.created_at))
    return read_retrieval(row, revision, corpus)


@router.get("/tickets/{ticket_id}/retrieval")
def latest_retrieval(ticket_id: TicketID, session: DatabaseSession) -> TicketRetrievalRead:
    get_ticket_or_404(session, ticket_id)
    row = session.scalar(select(TicketRetrieval).where(TicketRetrieval.ticket_id == ticket_id)
                         .order_by(TicketRetrieval.id.desc()).limit(1))
    if row is None:
        raise KnowledgeError(404, "No policy retrieval is saved for this ticket")
    analysis = latest_analysis(session, ticket_id)
    return read_retrieval(row, content_revision(session, ticket_id), document_revision(active_documents(session)),
                          review=bool(analysis and analysis.requires_human_review))


@router.get("/tickets/{ticket_id}/retrieval/history")
def retrieval_history(ticket_id: TicketID, session: DatabaseSession,
                      page: Annotated[int, Query(ge=1, le=1_000_000)] = 1) -> list[TicketRetrievalRead]:
    get_ticket_or_404(session, ticket_id)
    revision = content_revision(session, ticket_id)
    corpus = document_revision(active_documents(session))
    rows = session.scalars(select(TicketRetrieval).where(TicketRetrieval.ticket_id == ticket_id)
                           .order_by(TicketRetrieval.id.desc()).offset((page - 1) * 20).limit(20))
    analysis = latest_analysis(session, ticket_id)
    return [read_retrieval(row, revision, corpus, review=bool(analysis and analysis.requires_human_review)) for row in rows]
