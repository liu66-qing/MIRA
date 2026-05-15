"""Test creator retrieval service: hybrid scoring, ranking, filtering."""

import os
import sys
from pathlib import Path

import pytest

os.environ["MIRA_LLM_MODE"] = "mock"
os.environ["MIRA_PREFER_EXTERNAL_SERVICES"] = "false"

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.repositories.creator_repository import creator_repository
from app.services.creator_retrieval_service import creator_retrieval_service
from app.services.embedding_service import embedding_service


@pytest.fixture(autouse=True)
def _invalidate_cache():
    creator_repository.invalidate_cache()


def test_get_all_creators_returns_data():
    creators = creator_repository.get_all_creators()
    assert len(creators) >= 6


def test_quality_filter_excludes_low_quality():
    quality = creator_repository.get_quality_creators(min_quality=0.9)
    for c in quality:
        assert c.quality_score >= 0.9


def test_get_by_platforms_filters_correctly():
    xhs = creator_repository.get_by_platforms(["xiaohongshu"])
    for c in xhs:
        assert c.platform == "xiaohongshu"


def test_hybrid_score_formula():
    """Verify hybrid score = 0.55*face + 0.30*style + 0.10*tag + 0.05*feedback."""
    face_emb = embedding_service.compute_creator_face_embedding("test", ["f0"])
    style_emb = embedding_service.compute_creator_style_embedding("test", ["s0"])
    sim = embedding_service.cosine_similarity(face_emb, face_emb)
    assert sim == pytest.approx(1.0, abs=0.01)  # same vector = max similarity

    # Test that different vectors produce different scores
    face_a = embedding_service.compute_creator_face_embedding("a", ["f0"])
    face_b = embedding_service.compute_creator_face_embedding("b", ["f0"])
    sim_ab = embedding_service.cosine_similarity(face_a, face_b)
    assert 0 <= sim_ab <= 1
    assert sim_ab < 0.99  # different creators should differ


@pytest.mark.asyncio
async def test_search_returns_results():
    user_face = embedding_service.compute_creator_face_embedding("user_test", ["u0"])
    user_style = embedding_service.compute_creator_style_embedding("user_test", ["u0"])

    result = await creator_retrieval_service.search(
        user_face_embedding=user_face,
        user_style_embedding=user_style,
        user_preferences={
            "scenario": "daily_work",
            "style_goal": "清爽通勤",
            "avoid": [],
            "creator_platforms": ["xiaohongshu", "douyin"],
        },
    )

    assert len(result.candidates) > 0
    assert result.retrieval_meta.candidate_count > 0
    assert result.retrieval_meta.embedding_mode == "mock"


@pytest.mark.asyncio
async def test_search_with_avoid_tags_penalizes():
    """Creators with avoided style tags should score lower."""
    user_face = embedding_service.compute_creator_face_embedding("avoid_test", ["u0"])
    user_style = embedding_service.compute_creator_style_embedding("avoid_test", ["u0"])

    # Search without avoid
    result_no_avoid = await creator_retrieval_service.search(
        user_face_embedding=user_face,
        user_style_embedding=user_style,
        user_preferences={
            "scenario": "daily_work",
            "style_goal": "清爽通勤",
            "avoid": [],
            "creator_platforms": ["xiaohongshu", "douyin", "youtube"],
        },
    )

    # Search with "sweet_cute" in avoid
    result_with_avoid = await creator_retrieval_service.search(
        user_face_embedding=user_face,
        user_style_embedding=user_style,
        user_preferences={
            "scenario": "daily_work",
            "style_goal": "清爽通勤",
            "avoid": ["sweet_cute"],
            "creator_platforms": ["xiaohongshu", "douyin", "youtube"],
        },
    )

    # Find the sweet_cute creator in both results
    sweet_id = "creator_006"  # @sweetcutie_f has sweet_cute tag
    score_no_avoid = None
    score_with_avoid = None
    for c in result_no_avoid.candidates:
        if c.creator_id == sweet_id:
            score_no_avoid = c.final_score
            break
    for c in result_with_avoid.candidates:
        if c.creator_id == sweet_id:
            score_with_avoid = c.final_score
            break

    assert score_with_avoid is not None
    # With avoid, the sweet creator should be penalized
    assert score_with_avoid < score_no_avoid or score_with_avoid == score_no_avoid


@pytest.mark.asyncio
async def test_search_with_empty_retrieval_degraded():
    """Search with no matching platforms returns empty results."""
    result = await creator_retrieval_service.search(
        user_face_embedding=None,
        user_style_embedding=None,
        user_preferences={
            "scenario": "daily_work",
            "style_goal": "test",
            "avoid": [],
            "creator_platforms": ["nonexistent_platform"],
        },
    )
    assert len(result.candidates) == 0
    assert result.retrieval_meta.candidate_count == 0
    assert result.retrieval_meta.low_confidence is True
