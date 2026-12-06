from datetime import date, datetime
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models import Category, DocumentStatus, IndexStatus


MAX_DOCUMENT_BYTES = 65_536
MAX_UPLOAD_BYTES = 450_000
DocumentID = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")]
DocumentVersion = Annotated[int, Field(ge=1, le=1_000_000)]
DocumentTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160,
                                                pattern=r"^[^\x00-\x1f\x7f]+$")]


class RetrievalMethod(StrEnum):
    KEYWORD = "KEYWORD"
    SEMANTIC = "SEMANTIC"


class DocumentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: DocumentID
    version: DocumentVersion = 1
    title: DocumentTitle
    category: Category
    effective_date: date
    status: DocumentStatus = DocumentStatus.ACTIVE
    filename: Annotated[str, Field(min_length=1, max_length=96)]
    content: Annotated[str, Field(max_length=MAX_DOCUMENT_BYTES)]


class DocumentStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: DocumentStatus


class SectionRead(BaseModel):
    section_id: str
    heading: str
    text: str


class DocumentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    document_id: str
    version: int
    title: str
    category: Category
    effective_date: date
    status: DocumentStatus
    filename: str
    chunk_count: int
    index_status: IndexStatus
    indexed_model: str | None
    created_at: datetime
    is_current: bool = False


class DocumentRead(DocumentSummary):
    sections: list[SectionRead]


class RetrievalOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    method: RetrievalMethod = RetrievalMethod.KEYWORD
    top_k: Annotated[int, Field(ge=1, le=20)] = 5
    category: Category | None = None
    document_id: DocumentID | None = None


class KnowledgeSearch(RetrievalOptions):
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5200,
                                            pattern=r"^[^\x00]+$")]


class Evidence(BaseModel):
    document_id: str
    title: str
    version: int
    section_id: str
    section_heading: str
    chunk_id: str
    excerpt: str
    method: RetrievalMethod
    rank: int
    raw_score: float
    retrieval_time_ms: float


class SearchResult(BaseModel):
    method: RetrievalMethod
    insufficient_evidence: bool
    results: list[Evidence]
    retrieval_time_ms: float
    requires_human_review: bool = False


class TicketRetrievalRead(SearchResult):
    id: int
    ticket_id: int
    created_at: datetime
    is_stale: bool
