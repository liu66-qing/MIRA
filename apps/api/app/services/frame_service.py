"""Local frame extraction and quality filtering for creator ingest.

MVP mode does not download or decode real videos. It creates deterministic
frame records from creator/video identifiers so the ingest pipeline, schema,
trace, and tests can run before a real video worker is connected.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from app.schemas.creators import CreatorFrame


@dataclass(frozen=True)
class FrameExtractionSummary:
    total_frames: int
    accepted_frames: int
    rejected_frames: int


class FrameService:
    MAX_FRAMES_PER_VIDEO = 6

    @staticmethod
    def _score(seed: str, floor: float = 0.35, ceiling: float = 0.95) -> float:
        digest = hashlib.sha256(seed.encode("utf-8")).digest()
        raw = int.from_bytes(digest[:4], "big") / 0xFFFFFFFF
        return round(floor + raw * (ceiling - floor), 4)

    def extract_representative_frames(
        self,
        *,
        creator_id: str,
        video_id: str,
        source_url: str | None = None,
        keyframe_count: int = 5,
    ) -> list[CreatorFrame]:
        """Return one thumbnail plus up to five keyframes.

        The hard cap of six frames matches the backend technical design:
        cover image plus 3-5 representative frames.
        """
        safe_count = max(1, min(keyframe_count, self.MAX_FRAMES_PER_VIDEO - 1))
        frames: list[CreatorFrame] = [
            self._build_frame(
                creator_id=creator_id,
                video_id=video_id,
                frame_type="thumbnail",
                index=0,
                timestamp_ms=None,
                source_url=source_url,
            )
        ]

        for index in range(1, safe_count + 1):
            frames.append(
                self._build_frame(
                    creator_id=creator_id,
                    video_id=video_id,
                    frame_type="keyframe",
                    index=index,
                    timestamp_ms=index * 10_000,
                    source_url=source_url,
                )
            )

        return frames[: self.MAX_FRAMES_PER_VIDEO]

    def summarize(self, frames: list[CreatorFrame]) -> FrameExtractionSummary:
        accepted = [frame for frame in frames if frame.rejection_reason is None]
        return FrameExtractionSummary(
            total_frames=len(frames),
            accepted_frames=len(accepted),
            rejected_frames=len(frames) - len(accepted),
        )

    def accepted_frame_ids(self, frames: list[CreatorFrame]) -> list[str]:
        return [frame.id for frame in frames if frame.rejection_reason is None]

    def _build_frame(
        self,
        *,
        creator_id: str,
        video_id: str,
        frame_type: str,
        index: int,
        timestamp_ms: int | None,
        source_url: str | None,
    ) -> CreatorFrame:
        frame_id = f"frame_{hashlib.sha1(f'{video_id}:{index}'.encode('utf-8')).hexdigest()[:16]}"
        face_score = self._score(f"face:{creator_id}:{video_id}:{index}")
        style_score = self._score(f"style:{creator_id}:{video_id}:{index}")
        face_detected = face_score >= 0.5

        rejection_reason = None
        if not face_detected:
            rejection_reason = "no_clear_face"
        elif style_score < 0.5:
            rejection_reason = "low_style_quality"

        suffix = "webp"
        source_slug = hashlib.sha1((source_url or video_id).encode("utf-8")).hexdigest()[:10]
        storage_key = f"creator-frames/{creator_id}/{video_id}/{source_slug}_{index}.{suffix}"

        return CreatorFrame(
            id=frame_id,
            creator_id=creator_id,
            video_id=video_id,
            frame_type=frame_type,
            timestamp_ms=timestamp_ms,
            storage_key=storage_key,
            face_detected=face_detected,
            face_quality_score=face_score,
            style_quality_score=style_score,
            rejection_reason=rejection_reason,
        )


frame_service = FrameService()
