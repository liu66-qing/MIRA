import json
from pathlib import Path

from app.core.config import get_settings
from app.schemas.style import Questionnaire, ReferencePath


class RetrievalService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.path = Path(self.settings.data_dir) / "references.json"

    def _load(self) -> list[dict]:
        return json.loads(self.path.read_text(encoding="utf-8"))

    def get_reference_paths(self, questionnaire: Questionnaire, keywords: list[str]) -> list[ReferencePath]:
        refs = self._load()
        query_tags = {
            questionnaire.scenario.value,
            questionnaire.skin_type.value,
            questionnaire.makeup_experience,
            *[word.lower() for word in keywords],
        }

        def score(ref: dict) -> int:
            return len(query_tags.intersection(set(ref["tags"])))

        ranked = sorted(refs, key=score, reverse=True)[:3]
        while len(ranked) < 3:
            ranked.append(refs[len(ranked) % len(refs)])

        return [
            ReferencePath(
                title=item["title"],
                why_it_fits=item["reason"],
                execution_steps=item["steps"],
                citations=item["citations"],
            )
            for item in ranked[:3]
        ]


retrieval_service = RetrievalService()

