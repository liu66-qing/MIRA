"""MIMA MVP mirror analysis schemas.

Matches docs/API_SPEC.md and docs/AGENT_IO_SCHEMA.md contracts.
"""

from datetime import datetime
from enum import Enum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


# ── Enums ────────────────────────────────────────────────────────────────────

class AgeRange(str, Enum):
    r_18_24 = "18-24"
    r_25_30 = "25-30"
    r_31_40 = "31-40"
    r_40_plus = "40+"
    unknown = "unknown"


class SkinType(str, Enum):
    dry = "dry"
    oily = "oily"
    combination = "combination"
    sensitive = "sensitive"
    normal = "normal"
    unknown = "unknown"


class Scenario(str, Enum):
    daily_work = "daily_work"
    interview = "interview"
    date = "date"
    travel = "travel"
    formal = "formal"
    school = "school"
    other = "other"


class MakeupExperience(str, Enum):
    beginner = "beginner"
    intermediate = "intermediate"
    advanced = "advanced"
    unknown = "unknown"


class AnalysisGoal(str, Enum):
    creator_match_only = "creator_match_only"
    outfit_only = "outfit_only"
    beauty_only = "beauty_only"
    full_style_analysis = "full_style_analysis"


class TaskStatus(str, Enum):
    queued = "queued"
    running = "running"
    completed = "completed"
    partial = "partial"
    failed = "failed"
    expired = "expired"


class TraceStepStatus(str, Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    degraded = "degraded"
    corrected = "corrected"
    skipped = "skipped"
    failed = "failed"


# ── User preferences ─────────────────────────────────────────────────────────

class AnalyzeUserPreferences(BaseModel):
    age_range: AgeRange
    scenario: Scenario
    skin_type: SkinType
    budget_min: int = Field(ge=0)
    budget_max: int = Field(ge=0)
    style_goal: str = Field(min_length=1, max_length=500)
    avoid: list[str] = Field(default_factory=list, max_length=12)
    makeup_experience: MakeupExperience | None = None
    hair_preference: str | None = Field(default=None, max_length=80)
    color_preference: str | None = Field(default=None, max_length=80)
    creator_platforms: list[str] | None = Field(default=None, max_length=5)

    @model_validator(mode="after")
    def validate_budget(self) -> "AnalyzeUserPreferences":
        if self.budget_min > self.budget_max:
            raise ValueError("budget_min cannot be greater than budget_max")
        return self


class AnalyzeOptions(BaseModel):
    analysis_goal: AnalysisGoal = AnalysisGoal.full_style_analysis
    include_agent_trace: bool = True
    use_memory: bool = True
    max_creator_matches: int = Field(default=5, ge=1, le=10)


# ── Result models ────────────────────────────────────────────────────────────

class RepresentativeVideo(BaseModel):
    video_id: str
    title: str
    thumbnail_url: str
    platform: str | None = None


class CreatorMatch(BaseModel):
    creator_id: str
    name: str
    platform: str
    confidence: float = Field(ge=0, le=1)
    match_type: str | None = None
    final_score: float = Field(ge=0, le=1)
    face_similarity: float = Field(ge=0, le=1)
    style_similarity: float = Field(ge=0, le=1)
    content_tag_similarity: float = Field(ge=0, le=1)
    feedback_score: float = Field(ge=0, le=1)
    match_reasons: list[str] = Field(default_factory=list)
    reference_directions: list[str] = Field(default_factory=list)
    representative_videos: list[RepresentativeVideo] = Field(default_factory=list)
    do_not_copy: list[str] = Field(default_factory=list)


class StyleVerdict(BaseModel):
    main_style: str
    secondary_style: str | None = None
    keywords: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
    summary: str | None = None


class OutfitBlueprint(BaseModel):
    colors: list[str] = Field(default_factory=list)
    silhouette: list[str] = Field(default_factory=list)
    materials: list[str] = Field(default_factory=list)
    avoid: list[str] = Field(default_factory=list)


class ProductRecommendation(BaseModel):
    product_id: str
    category: str
    name: str
    price_cny: int
    why_fit: str
    risk_note: str | None = None


class MemorySummary(BaseModel):
    used_memory: bool = False
    applied_preferences: list[str] = Field(default_factory=list)


# ── Beauty Agent models ─────────────────────────────────────────────────────

class BeautyStep(BaseModel):
    """A single step in a makeup learning card."""
    order: int = Field(ge=1)
    instruction: str
    tip: str | None = None


class BeautyPlaybook(BaseModel):
    """A makeup learning card derived from a matched creator's style."""
    title: str
    based_on_creator_ids: list[str] = Field(default_factory=list)
    why_this_route: str
    skill_level: str = "beginner"  # beginner | intermediate | advanced
    steps: list[BeautyStep] = Field(default_factory=list)
    product_suggestions: list[ProductRecommendation] = Field(default_factory=list, max_length=3)


class BeautyAgentResult(BaseModel):
    """Output of the Creator Beauty Agent."""
    beauty_playbooks: list[BeautyPlaybook] = Field(default_factory=list, max_length=3)
    safety_notes: list[str] = Field(default_factory=list)


class MirrorAnalysisResult(BaseModel):
    style_verdict: StyleVerdict | None = None
    creator_matches: list[CreatorMatch] = Field(default_factory=list, max_length=6)
    outfit_blueprint: OutfitBlueprint | None = None
    beauty_playbooks: list[BeautyPlaybook] = Field(default_factory=list, max_length=3)
    representative_videos: list[RepresentativeVideo] = Field(default_factory=list)
    product_recommendations: list[ProductRecommendation] = Field(default_factory=list, max_length=3)
    safety_warnings: list[str] = Field(default_factory=list)
    memory_summary: MemorySummary = Field(default_factory=MemorySummary)


# ── Analyze request / response ───────────────────────────────────────────────

class AnalyzeRequest(BaseModel):
    user_id: str | None = None
    image_url: str | None = None
    image_base64: str | None = None
    user_preferences: AnalyzeUserPreferences
    options: AnalyzeOptions = Field(default_factory=AnalyzeOptions)


class AnalyzeResponse(BaseModel):
    task_id: str
    status: TaskStatus
    created_at: str
    estimated_seconds: int = 20
    next_poll_after_ms: int = 1200
    links: dict[str, str] = Field(default_factory=dict)
    orchestrator_preview: dict | None = None


# ── Result response ──────────────────────────────────────────────────────────

class ResultProgress(BaseModel):
    completed: int
    total: int
    message: str


class ResultResponse(BaseModel):
    task_id: str
    status: TaskStatus
    profile_id: str | None = None
    completed_at: str | None = None
    progress: ResultProgress | None = None
    current_agent: str | None = None
    next_poll_after_ms: int = 1500
    result: MirrorAnalysisResult | None = None
    degraded_reason: str | None = None
    degraded_agents: list[str] = Field(default_factory=list)
    links: dict[str, str] = Field(default_factory=dict)


# ── Trace response ───────────────────────────────────────────────────────────

class TraceToolCall(BaseModel):
    tool_name: str
    status: str
    duration_ms: int | None = None
    input_summary: str | None = None
    output_summary: str | None = None


class TraceStep(BaseModel):
    step_id: str
    agent: str
    status: TraceStepStatus
    started_at: str | None = None
    completed_at: str | None = None
    duration_ms: int | None = None
    summary: str
    tool_calls: list[TraceToolCall] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    error: str | None = None


class CriticCorrection(BaseModel):
    target: str
    before_summary: str
    after_summary: str
    reason: str


class MemoryUpdate(BaseModel):
    memory_type: str
    target: str
    weight_delta: float
    source: str


class TraceResponse(BaseModel):
    task_id: str
    status: str
    started_at: str | None = None
    completed_at: str | None = None
    orchestrator_plan: dict | None = None
    steps: list[TraceStep] = Field(default_factory=list)
    critic_corrections: list[CriticCorrection] = Field(default_factory=list)
    memory_updates: list[MemoryUpdate] = Field(default_factory=list)


# ── Feedback ─────────────────────────────────────────────────────────────────

class FeedbackEventType(str, Enum):
    like = "like"
    dislike = "dislike"
    save = "save"
    too_expensive = "too_expensive"
    wrong_skin_type = "wrong_skin_type"
    too_sweet = "too_sweet"
    more_daily = "more_daily"
    not_me = "not_me"
    other = "other"


class FeedbackTargetType(str, Enum):
    creator = "creator"
    style = "style"
    beauty_playbook = "beauty_playbook"
    product = "product"
    outfit = "outfit"
    overall = "overall"


class MirrorFeedbackRequest(BaseModel):
    user_id: str | None = None
    task_id: str
    profile_id: str | None = None
    target_type: FeedbackTargetType
    target_id: str | None = None
    event_type: FeedbackEventType
    reason: str | None = Field(default=None, max_length=500)
    metadata: dict | None = None

    @model_validator(mode="after")
    def validate_target(self) -> "MirrorFeedbackRequest":
        if self.target_type != FeedbackTargetType.overall and not self.target_id:
            raise ValueError("target_id is required unless target_type is overall")
        return self


class MemoryUpdateResult(BaseModel):
    applied: bool
    memory_type: str | None = None
    target: str | None = None
    weight_delta: float = 0.0
    message: str | None = None


class MirrorFeedbackResponse(BaseModel):
    feedback_id: str
    task_id: str
    created_at: str
    memory_update: MemoryUpdateResult | None = None


# ── Profile ──────────────────────────────────────────────────────────────────

class ProfileSnapshot(BaseModel):
    profile_id: str
    task_id: str
    created_at: str
    style_verdict: StyleVerdict | None = None


class ProfileMemory(BaseModel):
    liked_styles: list[str] = Field(default_factory=list)
    disliked_styles: list[str] = Field(default_factory=list)
    liked_creators: list[str] = Field(default_factory=list)
    budget_limit_cny: int | None = None
    scene_priority: list[str] = Field(default_factory=list)
    skin_type: str | None = None


class ProfileFavorites(BaseModel):
    creators: list[str] = Field(default_factory=list)
    outfits: list[str] = Field(default_factory=list)
    products: list[str] = Field(default_factory=list)


class ProfileHistoryEntry(BaseModel):
    task_id: str
    profile_id: str
    created_at: str
    summary: str | None = None


class ProfileResponse(BaseModel):
    user_id: str
    current_profile: ProfileSnapshot | None = None
    memory: ProfileMemory = Field(default_factory=ProfileMemory)
    favorites: ProfileFavorites = Field(default_factory=ProfileFavorites)
    history: list[ProfileHistoryEntry] = Field(default_factory=list)


# ── Structured error ─────────────────────────────────────────────────────────

class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict | None = None
    request_id: str | None = None
