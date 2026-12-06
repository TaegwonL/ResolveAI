from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.knowledge_schemas import RetrievalMethod
from app.models import ResponseStatus


class EvidenceStatus(StrEnum):
    SUFFICIENT = "SUFFICIENT"
    PARTIAL = "PARTIAL"
    INSUFFICIENT = "INSUFFICIENT"


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


PositiveID = Annotated[int, Field(ge=1, le=2**63 - 1)]
ChunkID = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
DraftText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=12000,
                                             pattern=r"^[^\x00-\x08\x0b\x0c\x0e-\x1f\x7f]+$")]


class QuoteChoice(StrictModel):
    chunk_id: ChunkID
    exact_excerpt: Annotated[str, StringConstraints(min_length=1, max_length=2000)]


class ModelDraft(StrictModel):
    excerpts: Annotated[list[QuoteChoice], Field(max_length=10)]


class Citation(QuoteChoice):
    document_id: str
    title: str
    version: int
    section_id: str
    section_heading: str


class DraftSnapshot(StrictModel):
    response_text: DraftText
    citations: list[Citation]
    evidence_status: EvidenceStatus
    evidence_coverage: list[str]
    requires_human_review: bool
    escalation_required: bool
    unanswered_points: list[str]
    limitations: list[str]
    generation_method: Literal["DEMO", "LLM", "SAFE_FALLBACK"]
    retrieval_method: RetrievalMethod
    provider: str
    model: str
    processing_time_ms: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    input_tokens: int | None
    output_tokens: int | None
    generated_at: datetime


class DraftRead(DraftSnapshot):
    id: int
    ticket_id: int
    retrieval_id: int
    classification_id: int | None
    predecessor_id: int | None
    status: ResponseStatus
    revision: int
    version: int
    created_at: datetime
    approved_at: datetime | None
    review_actor: str | None
    review_note: str | None
    is_stale: bool
    citation_validity: Literal["VALID", "INVALID", "NOT_APPLICABLE", "STALE"]
    claim_grounding: Literal["UNVERIFIED"] = "UNVERIFIED"
    approval_blockers: list[str]


class GenerateDraft(StrictModel):
    method: Literal["DEMO", "LLM"] = "DEMO"
    retrieval_method: RetrievalMethod | None = None
    retrieval_id: PositiveID | None = None
    top_k: Annotated[int, Field(ge=1, le=12)] = 5


class VersionRequest(StrictModel):
    expected_version: PositiveID


class RegenerateDraft(GenerateDraft, VersionRequest):
    pass


class EditDraft(VersionRequest):
    response_text: DraftText


class ApproveDraft(VersionRequest):
    sources_and_claims_reviewed: Literal[True]
    escalation_acknowledged: bool = False


class RejectDraft(VersionRequest):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class ResponseCounts(StrictModel):
    total: int
    by_status: dict[ResponseStatus, int]
