"""Test the local MVP creator ingest and frame filtering path."""

import os
import sys
from pathlib import Path

os.environ["MIRA_LLM_MODE"] = "mock"
os.environ["MIRA_PREFER_EXTERNAL_SERVICES"] = "false"

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.creator_ingest_service import CreatorIngestRequest, creator_ingest_service
from app.services.frame_service import frame_service


def test_frame_extraction_caps_each_video_at_six_frames():
    frames = frame_service.extract_representative_frames(
        creator_id="creator_test",
        video_id="video_test",
        source_url="https://example.com/video",
        keyframe_count=20,
    )
    assert len(frames) == 6
    assert frames[0].frame_type == "thumbnail"


def test_frame_summary_tracks_rejections():
    frames = frame_service.extract_representative_frames(
        creator_id="creator_test",
        video_id="video_quality_test",
        keyframe_count=5,
    )
    summary = frame_service.summarize(frames)
    assert summary.total_frames == len(frames)
    assert summary.accepted_frames + summary.rejected_frames == summary.total_frames


def test_creator_ingest_dry_run_builds_embedding_shape():
    result = creator_ingest_service.ingest(
        CreatorIngestRequest(
            platform="youtube",
            creator_url="https://youtube.com/@example",
            max_videos=2,
            dry_run=True,
        )
    )
    assert result.persisted is False
    assert len(result.videos) == 2
    assert len(result.frames) <= 12
    assert len(result.embedding.face_embedding or []) == 512
    assert len(result.embedding.style_embedding or []) == 512
    assert len(result.embedding.profile_embedding or []) == 1536
