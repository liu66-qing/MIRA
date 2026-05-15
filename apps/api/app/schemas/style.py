from datetime import datetime
from enum import Enum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class SkinType(str, Enum):
    dry = "dry"
    oily = "oily"
    combination = "combination"
    sensitive = "sensitive"
    normal = "normal"


class Scenario(str, Enum):
    daily_work = "daily_work"
    interview = "interview"
    date = "date"
    travel = "travel"
    formal = "formal"


class Questionnaire(BaseModel):
    age_range: Literal["18-24", "25-30", "31-40", "40+"] = "25-30"
    skin_type: SkinType
    budget_min: int = Field(ge=0, le=5000)
    budget_max: int = Field(ge=0, le=5000)
    scenario: Scenario
    style_goal: str = Field(min_length=2, max_length=160)
    avoid: list[str] = Field(default_factory=list, max_length=8)
    makeup_experience: Literal["beginner", "intermediate", "advanced"] = "beginner"
    hair_preference: str = Field(default="low_maintenance", max_length=80)
    color_preference: str = Field(default="open", max_length=80)

    @model_validator(mode="after")
    def validate_budget(self) -> "Questionnaire":
        if self.budget_min > self.budget_max:
            raise ValueError("budget_min cannot be greater than budget_max")
        return self


class ImageAsset(BaseModel):
    id: UUID
    filename: str
    storage_key: str
    content_type: str
    size_bytes: int
    analyzed_at: datetime
    delete_after: datetime


class ImageSignals(BaseModel):
    face_shape_hint: str = Field(max_length=80)
    contrast_level: Literal["low", "medium", "high"]
    feature_balance_notes: list[str] = Field(min_length=1, max_length=5)
    undertone_hint: Literal["warm", "cool", "neutral", "unknown"]
    safety_notice: str


class AestheticCoordinates(BaseModel):
    contrast: Literal["low", "medium", "high"]
    softness: Literal["soft", "balanced", "sharp"]
    maturity: Literal["youthful", "balanced", "mature"]
    brightness: Literal["muted", "balanced", "clear"]
    structure: Literal["relaxed", "balanced", "defined"]


class ProfileAgentOutput(BaseModel):
    persona: str = Field(min_length=8, max_length=120)
    aesthetic_coordinates: AestheticCoordinates
    skin_context: str = Field(min_length=8, max_length=220)
    evidence: list[str] = Field(min_length=3, max_length=6)
    guardrails: list[str] = Field(min_length=2, max_length=5)


class StyleAgentOutput(BaseModel):
    makeup_logic: list[str] = Field(min_length=3, max_length=6)
    hair_logic: list[str] = Field(min_length=2, max_length=5)
    outfit_logic: list[str] = Field(min_length=2, max_length=5)
    avoid_list: list[str] = Field(min_length=3, max_length=8)


class ReferencePath(BaseModel):
    title: str
    why_it_fits: str
    execution_steps: list[str] = Field(min_length=2, max_length=5)
    citations: list[str] = Field(min_length=1, max_length=3)


class RetrievalAgentOutput(BaseModel):
    reference_paths: list[ReferencePath] = Field(min_length=3, max_length=3)


class ProductItem(BaseModel):
    id: str
    name: str
    category: str
    price_cny: int
    reason: str
    scene: Scenario
    skin_types: list[SkinType]


class ProductAgentOutput(BaseModel):
    filter_summary: str
    product_map: list[ProductItem] = Field(min_length=1, max_length=8)
    rejected_count: int = Field(ge=0)


class StyleProfile(BaseModel):
    session_id: UUID
    aesthetic_coordinates: AestheticCoordinates
    makeup_logic: list[str]
    reference_paths: list[ReferencePath]
    product_map: list[ProductItem]
    avoid_list: list[str]
    skincare_safety_note: str
    summary: str


class QAWriterAgentOutput(BaseModel):
    style_profile: StyleProfile


class TraceEvent(BaseModel):
    agent: str
    status: Literal["ok", "failed"]
    message: str
    owned_key: str
    at: datetime


class ProfileRunResponse(BaseModel):
    session_id: UUID
    image_asset: ImageAsset
    image_signals: ImageSignals
    profile: StyleProfile
    trace: list[TraceEvent]


class FeedbackRequest(BaseModel):
    session_id: UUID
    rating: Literal[1, 2, 3, 4, 5]
    signal: Literal["useful", "too_generic", "wrong_budget", "wrong_skin_type", "unsafe", "other"]
    comment: str | None = Field(default=None, max_length=600)


class FeedbackResponse(BaseModel):
    id: UUID
    session_id: UUID
    created_at: datetime

