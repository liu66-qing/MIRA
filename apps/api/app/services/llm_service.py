"""LLM service: structured output generation for MIRA agents.

Supports two modes:
  - "openai": real LLM calls via OpenAI-compatible API (structured output / JSON schema)
  - "mock" (default): returns fallback values without network calls

Each high-level method accepts domain inputs and returns a typed Pydantic model.
Agents call these methods and handle the fallback path themselves.
"""

from collections.abc import Callable
from typing import TypeVar

import httpx
from pydantic import BaseModel

from app.core.config import get_settings

ModelT = TypeVar("ModelT", bound=BaseModel)


class LLMService:
    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def is_available(self) -> bool:
        """True when a real LLM backend is configured."""
        return self.settings.has_openai_config()

    # ── Generic structured output ───────────────────────────────────────────

    async def structured_output(
        self,
        schema: type[ModelT],
        prompt: str,
        fallback: Callable[[], ModelT],
    ) -> ModelT:
        if not self.is_available:
            return schema.model_validate(fallback().model_dump())

        try:
            return await self._structured_output_sdk(schema, prompt)
        except Exception:
            try:
                return await self._structured_output_http(schema, prompt)
            except Exception:
                return schema.model_validate(fallback().model_dump())

    async def _structured_output_sdk(self, schema: type[ModelT], prompt: str) -> ModelT:
        from openai import AsyncOpenAI

        client = AsyncOpenAI(
            api_key=self.settings.openai_api_key,
            base_url=self.settings.openai_base_url,
        )
        response = await client.responses.create(
            model=self.settings.llm_model,
            input=self._message_input(prompt),
            text={
                "format": {
                    "type": "json_schema",
                    "name": schema.__name__,
                    "schema": schema.model_json_schema(),
                    "strict": True,
                }
            },
        )
        return schema.model_validate_json(response.output_text)

    async def _structured_output_http(self, schema: type[ModelT], prompt: str) -> ModelT:
        if not self.settings.openai_base_url or not self.settings.openai_api_key:
            raise RuntimeError("OpenAI relay is not configured.")

        endpoint = f"{self.settings.openai_base_url.rstrip('/')}/responses"
        payload = {
            "model": self.settings.llm_model,
            "input": self._message_input(prompt),
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": schema.__name__,
                    "schema": schema.model_json_schema(),
                    "strict": True,
                }
            },
        }
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.settings.openai_api_key}",
        }
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(endpoint, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()
        output_text = data.get("output_text")
        if not output_text:
            output_text = self._extract_response_text(data)
        return schema.model_validate_json(output_text)

    # ── Domain-specific generation methods ──────────────────────────────────

    async def generate_style_verdict(
        self,
        prefs_json: dict,
        candidate_tags: list[str],
        persona_json: dict | None = None,
        memory_json: dict | None = None,
    ) -> "StyleVerdictLLMOutput":
        """Ask LLM to generate a style verdict given user context."""
        from app.schemas.mirror import StyleVerdict, OutfitBlueprint

        class StyleVerdictLLMOutput(BaseModel):
            main_style: str
            secondary_style: str | None = None
            keywords: list[str]
            confidence: float
            summary: str
            colors: list[str]
            silhouette: list[str]
            materials: list[str]
            avoid: list[str]

        prompt = self._build_style_prompt(prefs_json, candidate_tags, persona_json, memory_json)

        def fallback() -> StyleVerdictLLMOutput:
            return StyleVerdictLLMOutput(
                main_style="自然平衡感",
                secondary_style="灵活适配",
                keywords=["低饱和", "自然", "干净"],
                confidence=0.72,
                summary="基于规则引擎的默认风格方向。",
                colors=["米白", "浅灰"],
                silhouette=["直筒裤", "轻薄上衣"],
                materials=["细棉", "低反光针织"],
                avoid=["大面积高饱和粉色"],
            )

        return await self.structured_output(StyleVerdictLLMOutput, prompt, fallback)

    async def generate_beauty_playbook(
        self,
        creator_names: list[str],
        style_main: str,
        scenario: str,
        skill_level: str,
        skin_type: str,
    ) -> "BeautyPlaybookLLMOutput":
        """Ask LLM to generate a beauty playbook."""

        class BeautyStepLLM(BaseModel):
            order: int
            instruction: str
            tip: str | None = None

        class BeautyPlaybookLLMOutput(BaseModel):
            title: str
            why_this_route: str
            steps: list[BeautyStepLLM]

        prompt = (
            f"你是 MIRA 的美妆顾问 Agent。根据以下信息生成一个妆容学习卡：\n"
            f"- 参考博主: {', '.join(creator_names)}\n"
            f"- 风格方向: {style_main}\n"
            f"- 使用场景: {scenario}\n"
            f"- 用户化妆水平: {skill_level}\n"
            f"- 肤质: {skin_type}\n\n"
            f"要求：\n"
            f"1. title: 简短有吸引力的妆容名称（8字以内）\n"
            f"2. why_this_route: 为什么推荐这个方向（1-2句话）\n"
            f"3. steps: 3-6个步骤，每步有 instruction 和 tip\n"
            f"4. 不要提及身份识别、长相判断\n"
            f"5. 敏感肌需要额外提醒\n"
            f"6. 步骤要具体可执行，不要空泛建议\n"
        )

        def fallback() -> BeautyPlaybookLLMOutput:
            return BeautyPlaybookLLMOutput(
                title="自然清透日常妆",
                why_this_route="适合日常场景的低负担妆面。",
                steps=[
                    BeautyStepLLM(order=1, instruction="轻薄底妆统一肤色", tip="不追求强遮瑕"),
                    BeautyStepLLM(order=2, instruction="单色眼影自然晕染", tip="选择接近肤色的浅棕色"),
                    BeautyStepLLM(order=3, instruction="自然腮红提气色", tip="轻扫苹果肌"),
                    BeautyStepLLM(order=4, instruction="润唇膏收尾", tip="保持自然唇色"),
                ],
            )

        return await self.structured_output(BeautyPlaybookLLMOutput, prompt, fallback)

    async def generate_critic_review(
        self,
        style_verdict_json: dict | None,
        creator_matches_json: list[dict],
        products_json: list[dict],
        constraints: dict,
    ) -> "CriticReviewLLMOutput":
        """Ask LLM to review agent outputs for safety and coherence."""

        class CriticRewriteItem(BaseModel):
            target: str
            before_summary: str
            after_summary: str
            reason: str

        class CriticReviewLLMOutput(BaseModel):
            rewrites: list[CriticRewriteItem]
            safety_warnings: list[str]
            overall_coherence_score: float
            suggestions: list[str]

        prompt = (
            f"你是 MIRA 的安全审校 Agent（Critic）。审核以下 Agent 输出：\n\n"
            f"风格判断: {style_verdict_json}\n"
            f"博主匹配 (前3): {creator_matches_json[:3]}\n"
            f"产品推荐: {products_json[:3]}\n"
            f"硬约束: {constraints}\n\n"
            f"审核规则：\n"
            f"1. 禁止身份识别表达（'你长得像'、'一模一样'等）\n"
            f"2. 禁止医疗化表达（诊断、治疗承诺）\n"
            f"3. 禁止焦虑制造（'你的缺点是'、'必须改正'）\n"
            f"4. 检查预算约束是否被违反\n"
            f"5. 检查肤质风险是否被忽略\n\n"
            f"输出：rewrites（需要修正的表达）、safety_warnings（安全提醒）、"
            f"overall_coherence_score（0-1整体一致性）、suggestions（改进建议）。\n"
        )

        def fallback() -> CriticReviewLLMOutput:
            return CriticReviewLLMOutput(
                rewrites=[],
                safety_warnings=["妆容和护肤建议只用于日常风格参考，不构成医疗或皮肤诊断。"],
                overall_coherence_score=0.82,
                suggestions=[],
            )

        return await self.structured_output(CriticReviewLLMOutput, prompt, fallback)

    # ── Prompt builders ─────────────────────────────────────────────────────

    def _build_style_prompt(
        self,
        prefs_json: dict,
        candidate_tags: list[str],
        persona_json: dict | None,
        memory_json: dict | None,
    ) -> str:
        parts = [
            "你是 MIRA 的风格分析 Agent。根据以下用户信息生成风格判断：",
            f"\n用户偏好: {prefs_json}",
            f"\n候选博主风格标签: {candidate_tags}",
        ]
        if persona_json:
            parts.append(f"\n用户画像: {persona_json}")
        if memory_json:
            parts.append(f"\n历史记忆: {memory_json}")
        parts.append(
            "\n\n要求：\n"
            "1. main_style: 主风格方向（4-6字中文）\n"
            "2. secondary_style: 辅助风格（可选）\n"
            "3. keywords: 5-7个风格关键词\n"
            "4. confidence: 0-1的置信度\n"
            "5. summary: 1-2句话解释为什么推荐这个方向\n"
            "6. colors: 推荐色系（3-5个）\n"
            "7. silhouette: 推荐版型（3-5个）\n"
            "8. materials: 推荐材质（2-3个）\n"
            "9. avoid: 应避免的方向（2-4个）\n"
            "10. 不要使用绝对化表达，保持建议性语气\n"
        )
        return "".join(parts)

    @staticmethod
    def _message_input(prompt: str) -> list[dict]:
        return [
            {
                "type": "message",
                "role": "developer",
                "content": [
                    {
                        "type": "input_text",
                        "text": "You are MIRA's backend agent. Return only valid JSON that matches the requested schema.",
                    }
                ],
            },
            {
                "type": "message",
                "role": "user",
                "content": [
                    {
                        "type": "input_text",
                        "text": prompt,
                    }
                ],
            },
        ]

    @staticmethod
    def _extract_response_text(data: dict) -> str:
        chunks: list[str] = []
        for output in data.get("output", []):
            for content in output.get("content", []):
                text = content.get("text")
                if text:
                    chunks.append(text)
        if not chunks:
            raise RuntimeError("OpenAI relay response did not contain output text.")
        return "".join(chunks)


llm_service = LLMService()
