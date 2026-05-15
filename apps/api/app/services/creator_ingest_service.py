"""Creator ingest service for the MVP local video-ingest path.

This service intentionally starts with seed/local data. It does not call real
platform APIs yet; it prepares the same creator/video/frame/embedding shape the
Supabase pgvector path will use later.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from pydantic import BaseModel, Field, HttpUrl

from app.core.config import get_settings
from app.repositories.creator_repository import creator_repository
from app.schemas.creators import CreatorEmbedding, CreatorFrame, CreatorProfile, CreatorVideo
from app.services.embedding_service import embedding_service
from app.services.frame_service import frame_service


class CreatorIngestRequest(BaseModel):
    platform: str = Field(pattern="^(youtube|douyin|xiaohongshu)$")
    creator_url: HttpUrl | str
    max_videos: int = Field(default=3, ge=1, le=20)
    display_name: str | None = Field(default=None, max_length=80)
    style_tags: list[str] = Field(default_factory=list, max_length=12)
    content_tags: list[str] = Field(default_factory=list, max_length=12)
    dry_run: bool = True


class CreatorIngestResult(BaseModel):
    creator: CreatorProfile
    videos: list[CreatorVideo]
    frames: list[CreatorFrame]
    embedding: CreatorEmbedding
    accepted_frame_count: int
    rejected_frame_count: int
    persisted: bool


class CreatorIngestService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.path = Path(self.settings.data_dir) / "creator_seed.json"

    def ingest(self, request: CreatorIngestRequest) -> CreatorIngestResult:
        creator = self._build_creator_profile(request)
        videos = self._build_videos(creator.id, request)
        frames: list[CreatorFrame] = []
        for video in videos:
            frames.extend(
                frame_service.extract_representative_frames(
                    creator_id=creator.id,
                    video_id=video.id,
                    source_url=video.source_url,
                    keyframe_count=5,
                )
            )

        accepted_frame_ids = frame_service.accepted_frame_ids(frames)
        frame_summary = frame_service.summarize(frames)
        embedding = CreatorEmbedding(
            id=f"embedding_{hashlib.sha1(creator.id.encode('utf-8')).hexdigest()[:16]}",
            creator_id=creator.id,
            face_embedding=embedding_service.compute_creator_face_embedding(creator.id, accepted_frame_ids),
            style_embedding=embedding_service.compute_creator_style_embedding(creator.id, accepted_frame_ids),
            profile_embedding=embedding_service.compute_creator_profile_embedding(
                creator.id,
                creator.style_tags + creator.content_tags,
                creator.profile_summary or "",
            ),
            source_frame_ids=accepted_frame_ids,
        )

        creator.frame_count = frame_summary.accepted_frames
        creator.video_count = len(videos)
        creator.quality_score = self._quality_score(frames)

        persisted = False
        if not request.dry_run:
            self._upsert_creator_seed(creator)
            creator_repository.invalidate_cache()
            persisted = True

        return CreatorIngestResult(
            creator=creator,
            videos=videos,
            frames=frames,
            embedding=embedding,
            accepted_frame_count=frame_summary.accepted_frames,
            rejected_frame_count=frame_summary.rejected_frames,
            persisted=persisted,
        )

    def _build_creator_profile(self, request: CreatorIngestRequest) -> CreatorProfile:
        creator_url = str(request.creator_url)
        digest = hashlib.sha1(creator_url.encode("utf-8")).hexdigest()
        creator_id = f"creator_{digest[:12]}"
        handle = creator_url.rstrip("/").split("/")[-1] or creator_id
        style_tags = request.style_tags or ["clean_daily", "natural"]
        content_tags = request.content_tags or ["daily_life", "style_reference"]
        return CreatorProfile(
            id=creator_id,
            platform=request.platform,
            platform_creator_id=digest[:16],
            handle=handle,
            display_name=request.display_name or handle.lstrip("@") or "Seed Creator",
            bio="Local MVP seed creator generated from an ingest request.",
            style_tags=style_tags,
            content_tags=content_tags,
            profile_summary="整体视觉风格由本地 seed 入库流程生成，可用于 mock 检索和 pgvector 接口演示。",
            frame_count=0,
            video_count=0,
            quality_score=0.0,
        )

    def _build_videos(self, creator_id: str, request: CreatorIngestRequest) -> list[CreatorVideo]:
        videos: list[CreatorVideo] = []
        for index in range(1, request.max_videos + 1):
            video_id = f"video_{hashlib.sha1(f'{creator_id}:{index}'.encode('utf-8')).hexdigest()[:14]}"
            source_url = f"{str(request.creator_url).rstrip('/')}/video-{index}"
            videos.append(
                CreatorVideo(
                    id=video_id,
                    creator_id=creator_id,
                    platform_video_id=f"{request.platform}_{index:03d}",
                    source_url=source_url,
                    title=f"Seed reference video {index}",
                    description="Local seed video metadata for MVP ingest.",
                    thumbnail_url=None,
                    duration_seconds=60 + index * 15,
                    metadata={"ingest_mode": "local_seed"},
                )
            )
        return videos

    def _quality_score(self, frames: list[CreatorFrame]) -> float:
        accepted = [f for f in frames if f.rejection_reason is None]
        if not frames:
            return 0.0
        if not accepted:
            return 0.3
        avg = sum((f.face_quality_score or 0) + (f.style_quality_score or 0) for f in accepted)
        avg = avg / (2 * len(accepted))
        coverage = len(accepted) / len(frames)
        return round(max(0.0, min(1.0, 0.7 * avg + 0.3 * coverage)), 4)

    def _upsert_creator_seed(self, creator: CreatorProfile) -> None:
        existing: list[dict] = []
        if self.path.exists():
            existing = json.loads(self.path.read_text(encoding="utf-8"))
        serialized = creator.model_dump(mode="json")
        replaced = False
        for index, item in enumerate(existing):
            if item.get("id") == creator.id:
                existing[index] = serialized
                replaced = True
                break
        if not replaced:
            existing.append(serialized)
        self.path.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")


creator_ingest_service = CreatorIngestService()
