"""Creator data models matching docs/BACKEND_TECH_DESIGN.md section 6."""

from pydantic import BaseModel, Field


class CreatorProfile(BaseModel):
    """One row = one creator. The retrieval unit is the profile, not a single frame."""
    id: str
    platform: str  # youtube, douyin, xiaohongshu
    platform_creator_id: str
    handle: str
    display_name: str
    avatar_url: str | None = None
    bio: str | None = None
    style_tags: list[str] = Field(default_factory=list)
    content_tags: list[str] = Field(default_factory=list)
    profile_summary: str | None = None
    frame_count: int = 0
    video_count: int = 0
    quality_score: float = Field(default=0.0, ge=0, le=1)
    created_at: str | None = None
    updated_at: str | None = None


class CreatorVideo(BaseModel):
    """One row = one ingested video."""
    id: str
    creator_id: str
    platform_video_id: str
    source_url: str | None = None
    title: str | None = None
    description: str | None = None
    thumbnail_url: str | None = None
    published_at: str | None = None
    duration_seconds: int | None = None
    metadata: dict | None = None


class CreatorFrame(BaseModel):
    """One row = one cover or keyframe."""
    id: str
    creator_id: str
    video_id: str
    frame_type: str  # thumbnail, keyframe, face_crop
    timestamp_ms: int | None = None
    storage_key: str
    face_detected: bool = False
    face_quality_score: float | None = Field(default=None, ge=0, le=1)
    style_quality_score: float | None = Field(default=None, ge=0, le=1)
    rejection_reason: str | None = None


class CreatorEmbedding(BaseModel):
    """One row = one embedding version of a creator's aggregated vectors."""
    id: str
    creator_id: str
    face_embedding: list[float] | None = None
    style_embedding: list[float] | None = None
    profile_embedding: list[float] | None = None
    embedding_version: str = "arcface_v1+openclip_v1"
    aggregation_method: str = "weighted_mean"
    source_frame_ids: list[str] = Field(default_factory=list)


class CreatorCandidate(BaseModel):
    """Intermediate retrieval result before full ranking."""
    creator_id: str
    display_name: str
    platform: str
    handle: str
    style_tags: list[str] = Field(default_factory=list)
    content_tags: list[str] = Field(default_factory=list)
    profile_summary: str | None = None
    quality_score: float = Field(ge=0, le=1)
    face_similarity: float = Field(default=0.0, ge=0, le=1)
    style_similarity: float = Field(default=0.0, ge=0, le=1)
    content_tag_similarity: float = Field(default=0.0, ge=0, le=1)
    feedback_score: float = Field(default=0.0, ge=0, le=1)
    final_score: float = Field(default=0.0, ge=0, le=1)
    representative_video_ids: list[str] = Field(default_factory=list)


class RetrievalMeta(BaseModel):
    candidate_count: int = 0
    reranked_count: int = 0
    low_confidence: bool = False
    embedding_mode: str = "mock"


class CreatorSearchResult(BaseModel):
    candidates: list[CreatorCandidate] = Field(default_factory=list)
    retrieval_meta: RetrievalMeta = Field(default_factory=RetrievalMeta)
