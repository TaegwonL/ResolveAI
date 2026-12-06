from typing import Annotated, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.models import Category, ClassificationMethod, ClassificationPriority, NextAction, Priority, Sentiment


ShortRationale = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240,
                                                 pattern=r"^[^\x00-\x1f\x7f]+$")]


class Prediction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: Category
    priority: ClassificationPriority
    sentiment: Sentiment
    rationale: ShortRationale
    requires_human_review: Annotated[bool, Field(strict=True)]
    suggested_action: NextAction


class ClassificationResult(Prediction):
    classification_method: ClassificationMethod
    provider: Annotated[str, StringConstraints(min_length=1, max_length=80)]
    model: Annotated[str, StringConstraints(min_length=1, max_length=120)]
    processing_time_ms: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    classified_at: AwareDatetime


class ClassificationRead(ClassificationResult):
    id: int
    ticket_id: int
    is_stale: bool


class ClassificationHistory(BaseModel):
    items: list[ClassificationRead]
    page: int
    page_size: int
    total: int


class ClassifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    method: ClassificationMethod = ClassificationMethod.RULE_BASED


class ConfirmedLabels(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: Category | None
    priority: Priority | None


class ApplyClassification(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected: ConfirmedLabels | None = None
    category: Category | None = None
    priority: ClassificationPriority | None = None

    @model_validator(mode="after")
    def validate_override(self) -> Self:
        for field in self.model_fields_set & {"category", "priority"}:
            if getattr(self, field) is None or self.expected is None:
                raise ValueError("An override requires a label and the expected current labels")
        return self
