"""Creator retrieval service: hybrid similarity search and ranking.

Implements the scoring formula from BACKEND_TECH_DESIGN.md:
  final_score =
    0.55 * face_similarity
    + 0.30 * style_similarity
    + 0.10 * content_tag_similarity
    + 0.05 * feedback_score

Hard filters:
  - quality_score < 0.6 excluded
  - disliked creators down-weighted
  - avoid tags conflict down-weighted
"""

from app.repositories.creator_repository import creator_repository
from app.schemas.creators import CreatorCandidate, CreatorSearchResult, RetrievalMeta
from app.services.embedding_service import embedding_service


class CreatorRetrievalService:
    FACE_WEIGHT = 0.55
    STYLE_WEIGHT = 0.30
    TAG_WEIGHT = 0.10
    FEEDBACK_WEIGHT = 0.05

    # Confidence threshold: scores below this trigger low_confidence flag
    CONFIDENCE_THRESHOLD = 0.55
    RELAXED_CONFIDENCE_THRESHOLD = 0.35

    async def search(
        self,
        user_face_embedding: list[float] | None,
        user_style_embedding: list[float] | None,
        user_preferences: dict,
        memory_context: dict | None = None,
        limit: int = 20,
        relaxed_mode: bool = False,
    ) -> CreatorSearchResult:
        """Search for creator candidates using hybrid similarity scoring.

        Args:
            relaxed_mode: When True (confidence-gated retry), lowers the score
                threshold and reduces avoid-tag penalties to surface more candidates.
        """
        platforms = user_preferences.get("creator_platforms") or ["xiaohongshu", "douyin", "youtube"]
        avoid_tags: list[str] = user_preferences.get("avoid", [])
        liked_creators: list[str] = (memory_context or {}).get("liked_creators", [])
        disliked_styles: list[str] = (memory_context or {}).get("disliked_styles", [])

        profiles = creator_repository.get_by_platforms(platforms)
        candidates = creator_repository.to_candidates(profiles)

        for c in candidates:
            # Face similarity
            if user_face_embedding is not None:
                ce_face = embedding_service.compute_creator_face_embedding(c.creator_id, [f"{c.creator_id}_f0"])
                c.face_similarity = embedding_service.cosine_similarity(user_face_embedding, ce_face)
            else:
                c.face_similarity = 0.3

            # Style similarity
            if user_style_embedding is not None:
                ce_style = embedding_service.compute_creator_style_embedding(c.creator_id, [f"{c.creator_id}_s0"])
                c.style_similarity = embedding_service.cosine_similarity(user_style_embedding, ce_style)
            else:
                c.style_similarity = 0.3

            # Content tag similarity
            c.content_tag_similarity = self._compute_tag_similarity(
                user_preferences, c.style_tags, c.content_tags
            )

            # Feedback score
            if c.creator_id in liked_creators:
                c.feedback_score = 0.8
            elif any(ds in c.style_tags for ds in disliked_styles):
                c.feedback_score = 0.1
            else:
                c.feedback_score = 0.5

            # Avoid tag penalty — reduced in relaxed mode to surface more candidates
            if any(at in c.style_tags for at in avoid_tags):
                penalty = 0.9 if relaxed_mode else 0.7
                c.face_similarity *= penalty
                c.style_similarity *= penalty

            # Hybrid final score
            c.final_score = (
                self.FACE_WEIGHT * c.face_similarity
                + self.STYLE_WEIGHT * c.style_similarity
                + self.TAG_WEIGHT * c.content_tag_similarity
                + self.FEEDBACK_WEIGHT * c.feedback_score
            )

        ranked = sorted(candidates, key=lambda x: x.final_score, reverse=True)[:limit]

        threshold = self.RELAXED_CONFIDENCE_THRESHOLD if relaxed_mode else self.CONFIDENCE_THRESHOLD
        return CreatorSearchResult(
            candidates=ranked,
            retrieval_meta=RetrievalMeta(
                candidate_count=len(candidates),
                reranked_count=len(ranked),
                low_confidence=len(ranked) == 0 or ranked[0].final_score < threshold,
                embedding_mode=embedding_service.mode,
            ),
        )

    @staticmethod
    def _compute_tag_similarity(
        preferences: dict,
        style_tags: list[str],
        content_tags: list[str],
    ) -> float:
        """Simple Jaccard-like tag similarity against user preferences."""
        style_goal = preferences.get("style_goal", "").lower()
        scenario = preferences.get("scenario", "")

        if not style_tags and not content_tags:
            return 0.3

        score = 0.0
        # Scenario match via content tags
        scenario_map = {
            "daily_work": ["commute", "office", "daily_life", "everyday_style", "capsule_wardrobe", "easy_care"],
            "interview": ["office", "interview", "professional", "confidence", "power_dressing"],
            "date": ["date", "cozy", "warm_tone", "fresh", "soft_mood"],
            "travel": ["travel", "easy_care", "relaxed", "natural"],
            "formal": ["formal", "office", "professional", "structured", "business_casual"],
            "school": ["campus", "easy_care", "natural", "fresh"],
        }
        scenario_tags = scenario_map.get(scenario, [])
        all_tags = set(style_tags + content_tags)
        match_count = len(all_tags.intersection(scenario_tags))
        score += min(match_count / max(len(scenario_tags), 1), 1.0) * 0.6

        # Style goal keyword overlap
        goal_keywords = [w.strip() for w in style_goal.split("，") if w.strip()]
        goal_keywords.extend([w.strip() for w in style_goal.replace(",", " ").split() if w.strip()])
        tag_text = " ".join(style_tags + content_tags).lower()
        kw_match = sum(1 for kw in goal_keywords if kw.lower() in tag_text)
        score += min(kw_match / max(len(goal_keywords), 1), 1.0) * 0.4

        return round(max(0.0, min(1.0, score)), 4)


creator_retrieval_service = CreatorRetrievalService()
