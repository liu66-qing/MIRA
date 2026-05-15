"""Creator repository: loads and queries seed creator data.

MVP reads from local JSON. Supabase migration planned for Phase 5.
"""

import json
from pathlib import Path

from app.core.config import get_settings
from app.schemas.creators import CreatorCandidate, CreatorProfile


class CreatorRepository:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.path = Path(self.settings.data_dir) / "creator_seed.json"
        self._cache: list[dict] | None = None

    def _load(self) -> list[dict]:
        if self._cache is not None:
            return self._cache
        if not self.path.exists():
            return []
        self._cache = json.loads(self.path.read_text(encoding="utf-8"))
        return self._cache

    def invalidate_cache(self) -> None:
        self._cache = None

    def get_all_creators(self) -> list[CreatorProfile]:
        return [CreatorProfile.model_validate(c) for c in self._load()]

    def get_creator(self, creator_id: str) -> CreatorProfile | None:
        for c in self._load():
            if c["id"] == creator_id:
                return CreatorProfile.model_validate(c)
        return None

    def get_quality_creators(self, min_quality: float = 0.6) -> list[CreatorProfile]:
        return [
            CreatorProfile.model_validate(c)
            for c in self._load()
            if c.get("quality_score", 0) >= min_quality
        ]

    def get_by_platforms(self, platforms: list[str], min_quality: float = 0.6) -> list[CreatorProfile]:
        results: list[CreatorProfile] = []
        for c in self._load():
            if c["platform"] not in platforms:
                continue
            if c.get("quality_score", 0) < min_quality:
                continue
            results.append(CreatorProfile.model_validate(c))
        return results

    def to_candidates(self, profiles: list[CreatorProfile]) -> list[CreatorCandidate]:
        return [
            CreatorCandidate(
                creator_id=p.id,
                display_name=p.display_name,
                platform=p.platform,
                handle=p.handle,
                style_tags=p.style_tags,
                content_tags=p.content_tags,
                profile_summary=p.profile_summary,
                quality_score=p.quality_score,
            )
            for p in profiles
        ]


creator_repository = CreatorRepository()
