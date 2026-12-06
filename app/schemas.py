from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, computed_field, model_validator

from app.models import STATUS_TRANSITIONS, Category, HistoryAction, Priority, TicketStatus


Subject = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160,
                                          pattern=r"^[^\x00]+$")]
Description = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000,
                                              pattern=r"^[^\x00]+$")]


class TicketCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject: Subject
    description: Description


class TicketUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject: Subject | None = None
    description: Description | None = None
    category: Category | None = None
    priority: Priority | None = None

    @model_validator(mode="after")
    def validate_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Supply at least one editable field")
        for field in self.model_fields_set & {"subject", "description"}:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class StatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: TicketStatus


class TicketQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page: int = Field(default=1, ge=1, le=1_000_000)
    page_size: int = Field(default=10, ge=1, le=100)
    q: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ""
    category: Category | None = None
    priority: Priority | None = None
    status: TicketStatus | None = None
    sort: Literal["asc", "desc"] = "desc"


class TicketRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    subject: str
    description: str
    category: Category | None
    priority: Priority | None
    status: TicketStatus
    created_at: datetime
    updated_at: datetime
    is_demo: bool

    @computed_field
    @property
    def allowed_statuses(self) -> tuple[TicketStatus, ...]:
        return STATUS_TRANSITIONS[self.status]


class TicketPage(BaseModel):
    items: list[TicketRead]
    page: int
    page_size: int
    total: int


class HistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: int
    action: HistoryAction
    old_value: dict[str, str | None] | None
    new_value: dict[str, str | None]
    actor: str
    created_at: datetime


class TicketTimeline(BaseModel):
    ticket_id: int
    items: list[HistoryRead]


class DashboardSummary(BaseModel):
    total: int
    demo_total: int
    by_status: dict[TicketStatus, int]


class ValidationIssue(BaseModel):
    loc: list[str | int]
    msg: str
    type: str


class ApiError(BaseModel):
    detail: str
    issues: list[ValidationIssue] | None = None
