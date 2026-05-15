import json
from pathlib import Path

from app.core.config import get_settings
from app.schemas.mirror import (
    AnalyzeUserPreferences,
    ProductRecommendation,
    SkinType,
)
from app.schemas.style import ProductItem, Questionnaire


class ProductService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.path = Path(self.settings.data_dir) / "products.json"
        self._cache: list[dict] | None = None

    def _load(self) -> list[dict]:
        if self._cache is not None:
            return self._cache
        if not self.path.exists():
            return []
        try:
            self._cache = json.loads(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            self._cache = []
        return self._cache

    @staticmethod
    def _normalize_style_tags(style_tags: list[str]) -> set[str]:
        """Map user-facing Chinese style words to catalog tags."""
        mapping = {
            "低饱和": ["low_saturation", "muted", "soft", "neutral"],
            "干净": ["clean_daily", "fresh", "commute"],
            "亲和": ["soft", "fresh", "warm_tone"],
            "日常": ["daily_work", "commute", "everyday_style"],
            "结构清晰": ["structured", "structure", "office", "neutral"],
            "柔和": ["soft", "fresh", "low_contrast"],
            "光泽": ["fresh", "hydrating", "low-coverage"],
            "自然": ["natural", "fresh", "low-coverage"],
            "温暖": ["warm_tone", "soft"],
        }
        normalized: set[str] = set()
        for tag in style_tags:
            normalized.add(tag)
            normalized.update(mapping.get(tag, []))
        return normalized

    def hard_filter(self, questionnaire: Questionnaire) -> tuple[list[ProductItem], int]:
        all_products = self._load()
        accepted: list[ProductItem] = []
        rejected = 0

        for item in all_products:
            skin_match = questionnaire.skin_type.value in item["skin_types"]
            scene_match = questionnaire.scenario.value in item["scenarios"]
            budget_match = questionnaire.budget_min <= item["price_cny"] <= questionnaire.budget_max
            if not (skin_match and scene_match and budget_match):
                rejected += 1
                continue

            accepted.append(
                ProductItem(
                    id=item["id"],
                    name=item["name"],
                    category=item["category"],
                    price_cny=item["price_cny"],
                    reason=f"通过预算、肤质、场景硬过滤；标签：{', '.join(item['tags'][:3])}",
                    scene=questionnaire.scenario,
                    skin_types=item["skin_types"],
                )
            )

        return accepted[:8], rejected

    # ── MIMA MVP product filtering ───────────────────────────────────────────

    def filter_for_mirror(
        self,
        prefs: AnalyzeUserPreferences,
        style_tags: list[str],
    ) -> tuple[list[ProductRecommendation], int]:
        """Filter products for MIMA MVP with the product scoring formula.

        product_score =
          0.40 * style_tag_match
          + 0.25 * scenario_match
          + 0.20 * budget_fit
          + 0.10 * skin_type_fit
          + 0.05 * feedback_score
        """
        all_products = self._load()
        skin = prefs.skin_type.value
        budget_max = prefs.budget_max
        budget_min = prefs.budget_min
        scenario = prefs.scenario.value
        avoid_tags = [a.lower() for a in prefs.avoid]

        normalized_style_tags = self._normalize_style_tags(style_tags)
        scored: list[tuple[float, dict]] = []
        rejected = 0

        for item in all_products:
            # Hard filters
            price = item.get("price_cny", 9999)
            if price > budget_max:
                rejected += 1
                continue

            # Skin type: check avoid_skin_types if present
            avoid_skin: list[str] = item.get("avoid_skin_types", [])
            if skin in avoid_skin:
                rejected += 1
                continue

            # Skin match (if suitable_skin_types specified)
            skin_types: list[str] = item.get("skin_types", [])
            suitable: list[str] = item.get("suitable_skin_types", skin_types)
            skin_fit = 1.0 if not suitable or skin in suitable else 0.3

            # Scenario match
            scenarios: list[str] = item.get("scenarios", [])
            scenario_tags: list[str] = item.get("scenario_tags", scenarios)
            if scenario_tags and scenario not in scenario_tags:
                rejected += 1
                continue
            scenario_fit = 1.0

            # Budget fit (closer to budget_min = better)
            if budget_max > budget_min:
                budget_fit = 1.0 - (price - budget_min) / (budget_max - budget_min)
                budget_fit = max(0.1, min(1.0, budget_fit))
            else:
                budget_fit = 1.0

            # Style tag match
            item_tags: list[str] = item.get("style_tags", item.get("tags", []))
            item_tag_set = set(item_tags + item.get("scenario_tags", []) + item.get("scenarios", []))
            tag_overlap = len(normalized_style_tags.intersection(item_tag_set))
            if normalized_style_tags and tag_overlap == 0:
                rejected += 1
                continue
            style_fit = min(tag_overlap / max(len(normalized_style_tags), 1), 1.0) if normalized_style_tags else 0.5

            # Avoid tag penalty
            if any(at in " ".join(item_tags).lower() for at in avoid_tags):
                rejected += 1
                continue

            # Product score
            product_score = (
                0.40 * style_fit
                + 0.25 * scenario_fit
                + 0.20 * budget_fit
                + 0.10 * skin_fit
                + 0.05 * 0.5  # neutral feedback score
            )

            scored.append((product_score, item))

        scored.sort(key=lambda x: x[0], reverse=True)

        risk_categories = {"skincare", "base_makeup", "base"}
        products: list[ProductRecommendation] = []
        for score, item in scored[:3]:
            cat = item.get("category", "")
            risk_note = None
            if skin == "sensitive" and cat in risk_categories:
                risk_note = "敏感肌建议先局部试用；不构成医疗建议。"
            elif item.get("risk_notes"):
                risk_note = "; ".join(item["risk_notes"])

            # Build a real why_fit from actual matching signals
            item_tags: list[str] = item.get("style_tags", item.get("tags", []))
            matched_tags = [t for t in item_tags if t in normalized_style_tags]
            tag_reason = f"风格标签匹配：{', '.join(matched_tags[:2])}" if matched_tags else "整体风格方向吻合"
            budget_reason = f"¥{item.get('price_cny', 0)} 在预算范围内"
            skin_reason = f"适合{skin}肤质" if skin in item.get("skin_types", []) else ""
            why_parts = [tag_reason, budget_reason]
            if skin_reason:
                why_parts.append(skin_reason)
            why_fit = "；".join(why_parts) + f"（综合评分 {round(score * 100)}%）"

            products.append(
                ProductRecommendation(
                    product_id=item["id"],
                    category=cat,
                    name=item["name"],
                    price_cny=item.get("price_cny", 0),
                    why_fit=why_fit,
                    risk_note=risk_note,
                )
            )

        return products, rejected


product_service = ProductService()
