from datetime import UTC, date, datetime
from enum import StrEnum

from sqlalchemy import JSON, CheckConstraint, DateTime, Enum, ForeignKey, Index, String, Text, UniqueConstraint, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TypeDecorator


class Category(StrEnum):
    BILLING = "BILLING"
    ACCOUNT = "ACCOUNT"
    SHIPPING = "SHIPPING"
    PRODUCT = "PRODUCT"
    TECHNICAL_SUPPORT = "TECHNICAL_SUPPORT"
    OTHER = "OTHER"


class Priority(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    URGENT = "URGENT"


class TicketStatus(StrEnum):
    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    PENDING_REVIEW = "PENDING_REVIEW"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"


STATUS_TRANSITIONS = {
    TicketStatus.OPEN: (TicketStatus.IN_PROGRESS, TicketStatus.CLOSED),
    TicketStatus.IN_PROGRESS: (TicketStatus.OPEN, TicketStatus.PENDING_REVIEW),
    TicketStatus.PENDING_REVIEW: (TicketStatus.IN_PROGRESS, TicketStatus.RESOLVED),
    TicketStatus.RESOLVED: (TicketStatus.IN_PROGRESS, TicketStatus.CLOSED),
    TicketStatus.CLOSED: (),
}


class HistoryAction(StrEnum):
    CREATED = "CREATED"
    UPDATED = "UPDATED"
    STATUS_CHANGED = "STATUS_CHANGED"
    CLASSIFIED = "CLASSIFIED"
    RETRIEVED = "RETRIEVED"
    RESPONSE_GENERATED = "RESPONSE_GENERATED"
    RESPONSE_EDITED = "RESPONSE_EDITED"
    RESPONSE_SUBMITTED = "RESPONSE_SUBMITTED"
    RESPONSE_APPROVED = "RESPONSE_APPROVED"
    RESPONSE_REJECTED = "RESPONSE_REJECTED"
    RESPONSE_SUPERSEDED = "RESPONSE_SUPERSEDED"


class ClassificationPriority(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class Sentiment(StrEnum):
    POSITIVE = "POSITIVE"
    NEUTRAL = "NEUTRAL"
    NEGATIVE = "NEGATIVE"
    MIXED = "MIXED"


class ClassificationMethod(StrEnum):
    RULE_BASED = "RULE_BASED"
    LLM = "LLM"


class NextAction(StrEnum):
    ROUTE_TO_SUPPORT = "ROUTE_TO_SUPPORT"
    REQUEST_DETAILS = "REQUEST_DETAILS"
    REVIEW_TICKET = "REVIEW_TICKET"
    ESCALATE_NOW = "ESCALATE_NOW"


class UTCDateTime(TypeDecorator[datetime]):
    """Store UTC in SQLite and restore the timezone on reads."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        if value.utcoffset() is None:
            raise ValueError("A timezone-aware timestamp is required")
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect) -> datetime | None:
        return value.replace(tzinfo=UTC) if value is not None else None


class Base(DeclarativeBase):
    pass


class Ticket(Base):
    __tablename__ = "tickets"
    __table_args__ = (
        CheckConstraint("length(trim(subject)) BETWEEN 1 AND 160 AND instr(subject, char(0)) = 0",
                        name="ck_tickets_subject"),
        CheckConstraint("length(trim(description)) BETWEEN 1 AND 5000 AND instr(description, char(0)) = 0",
                        name="ck_tickets_description"),
        CheckConstraint("demo_key IS NULL OR length(trim(demo_key)) BETWEEN 1 AND 40",
                        name="ck_tickets_demo_key"),
        Index("ix_tickets_created_id", "created_at", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    subject: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text)
    category: Mapped[Category | None] = mapped_column(
        Enum(Category, native_enum=False, create_constraint=True, validate_strings=True), index=True
    )
    priority: Mapped[Priority | None] = mapped_column(
        Enum(Priority, native_enum=False, create_constraint=True, validate_strings=True), index=True
    )
    status: Mapped[TicketStatus] = mapped_column(
        Enum(TicketStatus, native_enum=False, create_constraint=True, validate_strings=True), index=True
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime())
    demo_key: Mapped[str | None] = mapped_column(String(40), unique=True)

    @property
    def is_demo(self) -> bool:
        return self.demo_key is not None


class TicketHistory(Base):
    __tablename__ = "ticket_history"
    __table_args__ = (
        CheckConstraint("length(trim(actor)) BETWEEN 1 AND 40", name="ck_ticket_history_actor"),
        CheckConstraint("old_value IS NULL OR json_type(old_value) = 'object'",
                        name="ck_ticket_history_old_value"),
        CheckConstraint("json_type(new_value) = 'object'", name="ck_ticket_history_new_value"),
        Index("ix_ticket_history_ticket_created_id", "ticket_id", "created_at", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id", ondelete="RESTRICT"))
    action: Mapped[HistoryAction] = mapped_column(
        Enum(HistoryAction, native_enum=False, create_constraint=True, validate_strings=True)
    )
    old_value: Mapped[dict[str, str | None] | None] = mapped_column(JSON(none_as_null=True))
    new_value: Mapped[dict[str, str | None]] = mapped_column(JSON(none_as_null=True))
    actor: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())


class TicketClassification(Base):
    __tablename__ = "ticket_classifications"
    __table_args__ = (
        CheckConstraint("processing_time_ms >= 0", name="ck_classification_processing_time"),
        CheckConstraint("content_revision >= 0", name="ck_classification_content_revision"),
        CheckConstraint("length(rationale) BETWEEN 1 AND 240", name="ck_classification_rationale"),
        Index("ix_classification_ticket_id", "ticket_id", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id", ondelete="RESTRICT"))
    content_revision: Mapped[int]
    category: Mapped[Category] = mapped_column(Enum(Category, native_enum=False, create_constraint=True))
    priority: Mapped[ClassificationPriority] = mapped_column(
        Enum(ClassificationPriority, native_enum=False, create_constraint=True)
    )
    sentiment: Mapped[Sentiment] = mapped_column(Enum(Sentiment, native_enum=False, create_constraint=True))
    rationale: Mapped[str] = mapped_column(String(240))
    requires_human_review: Mapped[bool]
    suggested_action: Mapped[NextAction] = mapped_column(Enum(NextAction, native_enum=False, create_constraint=True))
    classification_method: Mapped[ClassificationMethod] = mapped_column(
        Enum(ClassificationMethod, native_enum=False, create_constraint=True)
    )
    provider: Mapped[str] = mapped_column(String(80))
    model: Mapped[str] = mapped_column(String(120))
    processing_time_ms: Mapped[float]
    classified_at: Mapped[datetime] = mapped_column(UTCDateTime())


class DocumentStatus(StrEnum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"


class IndexStatus(StrEnum):
    PENDING = "PENDING"
    INDEXED = "INDEXED"
    FAILED = "FAILED"


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"
    __table_args__ = (
        UniqueConstraint("document_id", "version"),
        CheckConstraint("version > 0 AND chunk_count > 0", name="ck_document_version_chunks"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[str] = mapped_column(String(64))
    version: Mapped[int]
    title: Mapped[str] = mapped_column(String(160))
    category: Mapped[Category] = mapped_column(Enum(Category, native_enum=False, create_constraint=True))
    effective_date: Mapped[date]
    status: Mapped[DocumentStatus] = mapped_column(Enum(DocumentStatus, native_enum=False, create_constraint=True))
    filename: Mapped[str] = mapped_column(String(96))
    content_hash: Mapped[str] = mapped_column(String(64), unique=True)
    source: Mapped[str] = mapped_column(Text)
    sections: Mapped[list[dict]] = mapped_column(JSON)
    chunk_count: Mapped[int]
    index_status: Mapped[IndexStatus] = mapped_column(Enum(IndexStatus, native_enum=False, create_constraint=True))
    indexed_model: Mapped[str | None] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())


class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"

    chunk_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    document_pk: Mapped[int] = mapped_column(ForeignKey("knowledge_documents.id", ondelete="RESTRICT"), index=True)
    section_id: Mapped[str] = mapped_column(String(96))
    section_heading: Mapped[str] = mapped_column(String(160))
    start: Mapped[int]
    end: Mapped[int]
    excerpt: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(String(64))


class TicketRetrieval(Base):
    __tablename__ = "ticket_retrievals"
    __table_args__ = (Index("ix_ticket_retrievals_ticket_id_id", "ticket_id", "id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id", ondelete="RESTRICT"))
    content_revision: Mapped[int]
    corpus_revision: Mapped[str] = mapped_column(String(64))
    result: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())


class ResponseStatus(StrEnum):
    DRAFT = "DRAFT"
    PENDING_REVIEW = "PENDING_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    SUPERSEDED = "SUPERSEDED"


class TicketResponse(Base):
    __tablename__ = "ticket_responses"
    __table_args__ = (
        Index("ix_responses_ticket_id_id", "ticket_id", "id"),
        Index("ux_responses_ticket_approved", "ticket_id", unique=True, sqlite_where=text("status = 'APPROVED'")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id", ondelete="RESTRICT"))
    retrieval_id: Mapped[int] = mapped_column(ForeignKey("ticket_retrievals.id", ondelete="RESTRICT"))
    classification_id: Mapped[int | None] = mapped_column(ForeignKey("ticket_classifications.id", ondelete="RESTRICT"))
    predecessor_id: Mapped[int | None] = mapped_column(ForeignKey("ticket_responses.id", ondelete="RESTRICT"))
    status: Mapped[ResponseStatus] = mapped_column(Enum(ResponseStatus, native_enum=False, create_constraint=True))
    current_revision: Mapped[int]
    version: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    approved_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    review_actor: Mapped[str | None] = mapped_column(String(40))
    review_note: Mapped[str | None] = mapped_column(String(500))


class ResponseRevision(Base):
    __tablename__ = "response_revisions"

    response_id: Mapped[int] = mapped_column(ForeignKey("ticket_responses.id", ondelete="RESTRICT"), primary_key=True)
    revision: Mapped[int] = mapped_column(primary_key=True)
    snapshot: Mapped[dict] = mapped_column(JSON)
    actor: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
