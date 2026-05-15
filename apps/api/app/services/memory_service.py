"""Memory service: manages user preference memory with decay and accumulation.

Implements a weighted memory system where:
  - Recent interactions have higher weight
  - Old preferences decay over time (exponential decay)
  - Conflicting signals cancel each other out
  - Memory is bounded (max items per category)

This enables the multi-agent system to provide increasingly personalized
recommendations for returning users while gracefully handling preference changes.
"""

from datetime import UTC, datetime
from typing import TypedDict

from app.repositories.task_repository import task_repository


class MemoryEntry(TypedDict, total=False):
    value: str
    weight: float
    last_updated: str
    source: str


class MemoryConfig:
    """Tunable parameters for the memory system."""
    MAX_LIKED_STYLES: int = 15
    MAX_DISLIKED_STYLES: int = 20
    MAX_LIKED_CREATORS: int = 20
    MAX_SCENE_PRIORITY: int = 8
    DECAY_RATE: float = 0.85  # per-session decay multiplier
    MIN_WEIGHT: float = 0.05  # below this, entries are pruned
    LIKE_WEIGHT: float = 0.3
    DISLIKE_WEIGHT: float = 0.25
    SAVE_WEIGHT: float = 0.4
    IMPLICIT_WEIGHT: float = 0.15  # from style_verdict, not explicit feedback


class MemoryService:
    """Manages user preference memory with weighted decay and accumulation."""

    def __init__(self, config: MemoryConfig | None = None):
        self.config = config or MemoryConfig()

    def get_memory(self, user_id: str) -> dict:
        """Load user memory from storage."""
        stored = task_repository.get_profile(user_id)
        if not stored:
            return {}
        return stored.get("memory", {})

    def apply_session_decay(self, memory: dict) -> dict:
        """Apply time-based decay to all weighted entries.

        Called at the start of each new analysis session to ensure
        old preferences gradually lose influence.
        """
        decay = self.config.DECAY_RATE

        # Decay weighted entries
        if "weighted_styles" in memory:
            for entry in memory["weighted_styles"]:
                entry["weight"] = round(entry["weight"] * decay, 4)
            # Prune entries below threshold
            memory["weighted_styles"] = [
                e for e in memory["weighted_styles"]
                if abs(e["weight"]) >= self.config.MIN_WEIGHT
            ]

        if "weighted_creators" in memory:
            for entry in memory["weighted_creators"]:
                entry["weight"] = round(entry["weight"] * decay, 4)
            memory["weighted_creators"] = [
                e for e in memory["weighted_creators"]
                if abs(e["weight"]) >= self.config.MIN_WEIGHT
            ]

        return memory

    def accumulate_from_analysis(
        self,
        user_id: str,
        style_main: str | None,
        style_keywords: list[str],
        scenario: str,
        avoid_tags: list[str],
        budget_max: int,
        skin_type: str,
        creator_matches: list[str],
    ) -> dict:
        """Accumulate memory from a completed analysis session.

        This is called after each successful pipeline run to update
        the user's long-term memory with implicit signals.
        """
        memory = self.get_memory(user_id)
        now = datetime.now(UTC).isoformat()

        # Apply decay first
        memory = self.apply_session_decay(memory)

        # ── Accumulate liked_styles (implicit from analysis) ──────────────────
        liked_styles: list[str] = memory.get("liked_styles", [])
        if style_main and style_main not in liked_styles:
            liked_styles.append(style_main)
        # Keep bounded
        liked_styles = liked_styles[-self.config.MAX_LIKED_STYLES:]
        memory["liked_styles"] = liked_styles

        # ── Accumulate disliked_styles ────────────────────────────────────────
        disliked_styles: list[str] = memory.get("disliked_styles", [])
        for tag in avoid_tags:
            if tag not in disliked_styles:
                disliked_styles.append(tag)
        disliked_styles = disliked_styles[-self.config.MAX_DISLIKED_STYLES:]
        memory["disliked_styles"] = disliked_styles

        # ── Scene priority (most recent first) ───────────────────────────────
        scene_priority: list[str] = memory.get("scene_priority", [])
        if scenario in scene_priority:
            scene_priority.remove(scenario)
        scene_priority = [scenario] + scene_priority
        scene_priority = scene_priority[:self.config.MAX_SCENE_PRIORITY]
        memory["scene_priority"] = scene_priority

        # ── Budget and skin type (latest wins) ────────────────────────────────
        memory["budget_limit_cny"] = budget_max
        memory["skin_type"] = skin_type

        # ── Session counter ───────────────────────────────────────────────────
        memory["session_count"] = memory.get("session_count", 0) + 1
        memory["last_session_at"] = now

        # ── Weighted style keywords ──────────────────────────────────────────
        weighted_styles: list[dict] = memory.get("weighted_styles", [])
        for kw in style_keywords[:5]:
            existing = next((e for e in weighted_styles if e["value"] == kw), None)
            if existing:
                existing["weight"] = min(1.0, existing["weight"] + self.config.IMPLICIT_WEIGHT)
                existing["last_updated"] = now
            else:
                weighted_styles.append({
                    "value": kw,
                    "weight": self.config.IMPLICIT_WEIGHT,
                    "last_updated": now,
                    "source": "analysis_implicit",
                })
        # Sort by weight descending, keep bounded
        weighted_styles.sort(key=lambda x: -x["weight"])
        memory["weighted_styles"] = weighted_styles[:30]

        return memory

    def accumulate_from_feedback(
        self,
        user_id: str,
        target_type: str,
        target_id: str,
        event_type: str,
    ) -> dict:
        """Accumulate memory from explicit user feedback.

        Feedback has higher weight than implicit signals from analysis.
        """
        memory = self.get_memory(user_id)
        now = datetime.now(UTC).isoformat()

        if target_type == "creator":
            liked_creators: list[str] = memory.get("liked_creators", [])
            if event_type in ("like", "save"):
                if target_id not in liked_creators:
                    liked_creators.append(target_id)
                # Also add to weighted_creators
                weighted_creators: list[dict] = memory.get("weighted_creators", [])
                existing = next((e for e in weighted_creators if e["value"] == target_id), None)
                weight = self.config.SAVE_WEIGHT if event_type == "save" else self.config.LIKE_WEIGHT
                if existing:
                    existing["weight"] = min(1.0, existing["weight"] + weight)
                    existing["last_updated"] = now
                else:
                    weighted_creators.append({
                        "value": target_id,
                        "weight": weight,
                        "last_updated": now,
                        "source": f"feedback_{event_type}",
                    })
                weighted_creators.sort(key=lambda x: -x["weight"])
                memory["weighted_creators"] = weighted_creators[:self.config.MAX_LIKED_CREATORS]
            elif event_type == "dislike":
                if target_id in liked_creators:
                    liked_creators.remove(target_id)
            memory["liked_creators"] = liked_creators[-self.config.MAX_LIKED_CREATORS:]

        elif target_type == "style":
            if event_type in ("like", "save"):
                liked_styles: list[str] = memory.get("liked_styles", [])
                if target_id not in liked_styles:
                    liked_styles.append(target_id)
                memory["liked_styles"] = liked_styles[-self.config.MAX_LIKED_STYLES:]
            elif event_type in ("dislike", "not_me"):
                disliked_styles: list[str] = memory.get("disliked_styles", [])
                if target_id not in disliked_styles:
                    disliked_styles.append(target_id)
                memory["disliked_styles"] = disliked_styles[-self.config.MAX_DISLIKED_STYLES:]

        elif target_type == "product":
            if event_type == "too_expensive":
                # Signal to lower budget expectations
                current_budget = memory.get("budget_limit_cny", 500)
                memory["budget_limit_cny"] = max(50, int(current_budget * 0.8))

        memory["last_feedback_at"] = now
        return memory

    def get_persona_signals(self, memory: dict) -> dict:
        """Extract persona-building signals from memory for the orchestrator.

        Returns a summary dict that the orchestrator uses to build UserPersona.
        """
        session_count = memory.get("session_count", 0)
        weighted_styles = memory.get("weighted_styles", [])
        weighted_creators = memory.get("weighted_creators", [])

        # Top style preferences by weight
        top_styles = [e["value"] for e in weighted_styles[:5] if e["weight"] > 0.2]

        # Top creators by weight
        top_creators = [e["value"] for e in weighted_creators[:5] if e["weight"] > 0.2]

        # Confidence boost based on memory richness
        confidence_boost = 0.0
        if session_count >= 3:
            confidence_boost += 0.05
        if len(top_styles) >= 3:
            confidence_boost += 0.05
        if top_creators:
            confidence_boost += 0.03

        return {
            "session_count": session_count,
            "is_returning": session_count > 0,
            "top_weighted_styles": top_styles,
            "top_weighted_creators": top_creators,
            "confidence_boost": round(min(0.15, confidence_boost), 3),
            "skip_cold_start": session_count >= 3 and len(top_styles) >= 3,
            "last_session_at": memory.get("last_session_at"),
        }


memory_service = MemoryService()
