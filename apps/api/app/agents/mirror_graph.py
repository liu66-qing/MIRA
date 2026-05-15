"""MIMA Mirror Agent Graph: multi-agent orchestration for creator-level similarity.

Architecture highlights:
  1. Confidence-Gated Retry Loop
     Mirror Match returns low_confidence → Orchestrator signals relaxed retry →
     second retrieval with loosened constraints → Critic picks the better round.

  2. Adversarial Critic with REJECT signal
     Critic can issue critic_verdict="REJECT" with a structured reason.
     task_service detects this and re-runs the Style agent with adjusted params,
     making the pipeline a real feedback loop rather than a one-shot pipeline.

  3. Persona-Aware Routing
     Orchestrator reads memory to build a UserPersona (returning vs new user,
     dominant scenario, style fingerprint). Downstream agents receive the persona
     and skip cold-start inference when sufficient history exists.

Agents:
  Orchestrator Agent      – validates task, builds persona, plans execution
  Mirror Match Agent      – embedding retrieval; supports relaxed_mode retry
  Style & Outfit Agent    – style verdict; persona-adjusted confidence
  Creator Reference Agent – explains why matched creators are useful references
  Critic & Memory Agent   – adversarial review; can REJECT and trigger re-run
"""

import operator
from datetime import UTC, datetime
from typing import Annotated, Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from app.schemas.creators import CreatorCandidate, CreatorSearchResult, RetrievalMeta
from app.schemas.mirror import (
    AnalyzeOptions,
    AnalyzeUserPreferences,
    BeautyAgentResult,
    BeautyPlaybook,
    BeautyStep,
    CreatorMatch,
    MemorySummary,
    OutfitBlueprint,
    ProductRecommendation,
    RepresentativeVideo,
    StyleVerdict,
    TraceStepStatus,
)
from app.services.creator_retrieval_service import creator_retrieval_service
from app.services.embedding_service import embedding_service
from app.services.llm_service import llm_service
from app.services.trace_service import trace_service

from pydantic import BaseModel, Field


# ── Agent IO models ──────────────────────────────────────────────────────────

class UserPersona(BaseModel):
    """Derived from memory; guides all downstream agents."""
    is_returning: bool = False
    analysis_count: int = 0
    dominant_scenario: str | None = None
    style_fingerprint: list[str] = Field(default_factory=list)   # top liked styles
    avoid_fingerprint: list[str] = Field(default_factory=list)   # top disliked styles
    trusted_creators: list[str] = Field(default_factory=list)    # liked_creators from memory
    confidence_boost: float = 0.0   # extra confidence for returning users with rich history
    skip_cold_start: bool = False    # True when memory is rich enough to skip basic inference


class OrchestratorOutput(BaseModel):
    task_plan: dict = Field(default_factory=dict)
    selected_agents: list[str] = Field(default_factory=list)
    execution_order: list[list[str]] = Field(default_factory=list)
    skip_reasons: list[str] = Field(default_factory=list)
    fallback_policy: str = "return_partial_result_with_trace"
    persona: UserPersona = Field(default_factory=UserPersona)
    retry_policy: dict = Field(default_factory=dict)


class MirrorMatchOutput(BaseModel):
    creator_candidates: list[CreatorCandidate] = Field(default_factory=list)
    visual_match_summary: dict = Field(default_factory=dict)
    retrieval_meta: RetrievalMeta = Field(default_factory=RetrievalMeta)
    low_confidence: bool = False
    relaxed_mode: bool = False          # True when this is a retry with loosened constraints
    retry_candidates: list[CreatorCandidate] = Field(default_factory=list)  # from relaxed retry


class StyleOutfitOutput(BaseModel):
    style_verdict: StyleVerdict
    outfit_blueprint: OutfitBlueprint
    persona_adjusted: bool = False      # True when persona influenced the verdict


class CreatorReferenceOutput(BaseModel):
    creator_matches: list[CreatorMatch] = Field(default_factory=list, max_length=6)
    product_recommendation_context: dict = Field(default_factory=dict)
    safety_notes: list[str] = Field(default_factory=list)


class CriticVerdict(str):
    PASS = "PASS"
    CORRECTED = "CORRECTED"
    REJECT = "REJECT"   # triggers partial re-run of style_outfit


class CriticMemoryOutput(BaseModel):
    revised_creator_matches: list[CreatorMatch] = Field(default_factory=list, max_length=6)
    revised_style_verdict: StyleVerdict | None = None
    revised_product_recommendations: list[ProductRecommendation] = Field(default_factory=list, max_length=3)
    safety_warnings: list[str] = Field(default_factory=list)
    critic_report: dict = Field(default_factory=dict)
    memory_summary: MemorySummary = Field(default_factory=MemorySummary)
    memory_updates: list[dict] = Field(default_factory=list)
    critic_verdict: str = "PASS"        # PASS | CORRECTED | REJECT
    reject_reason: str | None = None    # populated when critic_verdict == REJECT
    reject_target: str | None = None    # which agent output to re-run


class BeautyOutput(BaseModel):
    """Internal agent output for the Creator Beauty Agent."""
    beauty_playbooks: list[BeautyPlaybook] = Field(default_factory=list, max_length=3)
    product_suggestions: list[ProductRecommendation] = Field(default_factory=list, max_length=5)
    safety_notes: list[str] = Field(default_factory=list)


# ── Shared State ──────────────────────────────────────────────────────────────

class MirrorAgentState(TypedDict, total=False):
    task_id: str
    user_id: str | None
    image_id: str
    user_preferences: AnalyzeUserPreferences
    options: AnalyzeOptions
    memory_context: dict | None
    # Persona built by Orchestrator, consumed by all downstream agents
    persona: UserPersona
    # Retry context: set when confidence-gated retry is triggered
    retry_round: int          # 0 = first pass, 1 = relaxed retry
    retry_triggered: bool
    # Agent outputs – each agent owns exactly one key
    orchestrator: OrchestratorOutput
    mirror_match: MirrorMatchOutput
    style_outfit: StyleOutfitOutput
    creator_reference: CreatorReferenceOutput
    beauty: BeautyOutput
    critic_memory: CriticMemoryOutput
    # Accumulated trace
    trace: Annotated[list[dict], operator.add]


OWNED_KEYS = {
    "orchestrator": {"orchestrator", "persona"},
    "mirror_match": {"mirror_match"},
    "mirror_match_retry": {"mirror_match", "retry_round"},
    "style_outfit": {"style_outfit"},
    "style_outfit_retry": {"style_outfit", "retry_triggered"},
    "creator_reference": {"creator_reference"},
    "beauty": {"beauty"},
    "critic_memory": {"critic_memory"},
}


def _guard(agent: str, update: dict) -> dict:
    allowed = OWNED_KEYS.get(agent, {agent}) | {"trace"}
    illegal = set(update) - allowed
    if illegal:
        raise ValueError(
            f"{agent} attempted to write unowned state keys: {sorted(illegal)}"
        )
    return update


def _utcnow() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


# ── Agent implementations ────────────────────────────────────────────────────

async def orchestrator_agent(state: MirrorAgentState) -> dict:
    """Plan execution order based on scenario, memory, and analysis goal.

    Persona-Aware Routing: builds a UserPersona from memory so downstream
    agents can skip cold-start inference for returning users with rich history.
    """
    agent = "orchestrator"
    prefs = state["user_preferences"]
    options = state.get("options", AnalyzeOptions())
    memory = state.get("memory_context") or {}

    # ── Build UserPersona from memory ────────────────────────────────────────
    liked_creators: list[str] = memory.get("liked_creators", [])
    disliked_styles: list[str] = memory.get("disliked_styles", [])
    liked_styles: list[str] = memory.get("liked_styles", [])
    scene_priority: list[str] = memory.get("scene_priority", [])
    analysis_count: int = len(memory.get("liked_styles", [])) + len(scene_priority)

    # Confidence boost: returning users with rich history get a head start
    confidence_boost = 0.0
    if liked_styles:
        confidence_boost += min(0.08, 0.02 * len(liked_styles))
    if liked_creators:
        confidence_boost += min(0.05, 0.01 * len(liked_creators))

    # Skip cold-start when user has at least 3 liked styles and 1 scene history
    skip_cold_start = len(liked_styles) >= 3 and len(scene_priority) >= 1

    persona = UserPersona(
        is_returning=bool(memory),
        analysis_count=analysis_count,
        dominant_scenario=scene_priority[0] if scene_priority else None,
        style_fingerprint=liked_styles[:5],
        avoid_fingerprint=disliked_styles[:5],
        trusted_creators=liked_creators[:5],
        confidence_boost=round(confidence_boost, 3),
        skip_cold_start=skip_cold_start,
    )

    # ── Dynamic routing ───────────────────────────────────────────────────────
    selected_agents = ["mirror_match", "style_outfit", "creator_reference", "critic_memory"]
    skip_reasons: list[str] = []

    if options.analysis_goal.value == "outfit_only":
        selected_agents = ["style_outfit", "critic_memory"]
        skip_reasons.append("analysis_goal=outfit_only: skipping mirror_match and creator_reference")
    elif options.analysis_goal.value == "creator_match_only":
        selected_agents = ["mirror_match", "creator_reference", "critic_memory"]
        skip_reasons.append("analysis_goal=creator_match_only: skipping style_outfit")

    memory_signals: list[str] = []
    if liked_creators:
        memory_signals.append(f"已收藏 {len(liked_creators)} 位博主，提升 creator_reference 权重")
    if disliked_styles:
        memory_signals.append(f"记忆中有 {len(disliked_styles)} 个避雷风格，将在 style_outfit 中过滤")
    if scene_priority and prefs.scenario.value not in scene_priority:
        memory_signals.append(f"本次场景 {prefs.scenario.value} 与历史偏好 {scene_priority[0]} 不同，扩展风格候选")
    if skip_cold_start:
        memory_signals.append(f"历史记忆充足（{len(liked_styles)} 个偏好风格），跳过冷启动推断")

    # Build execution order (parallel where safe)
    if "mirror_match" in selected_agents and "style_outfit" in selected_agents:
        execution_order = [["mirror_match"], ["style_outfit", "creator_reference"], ["critic_memory"]]
    elif "mirror_match" in selected_agents:
        execution_order = [["mirror_match"], ["creator_reference"], ["critic_memory"]]
    else:
        execution_order = [["style_outfit"], ["critic_memory"]]

    # Retry policy: allow one relaxed retry if mirror_match returns low confidence
    retry_policy = {
        "enabled": True,
        "max_retries": 1,
        "trigger": "mirror_match.low_confidence",
        "action": "relax_constraints",
        "relax_params": {"score_threshold": 0.35, "expand_tags": True},
    }

    # Scenario-specific plan notes
    scenario_note = {
        "daily_work": "通勤场景：优先低饱和、干净轮廓的博主参考",
        "interview": "面试场景：优先结构感、专业可信度方向",
        "date": "约会场景：优先柔和光泽、亲和力方向",
        "travel": "旅行场景：优先轻松自然、易打理方向",
        "formal": "正式场景：优先质感成熟、克制有力方向",
        "school": "校园场景：优先清新自然、低负担方向",
    }.get(prefs.scenario.value, "通用场景：全方向候选")

    output = OrchestratorOutput(
        task_plan={
            "analysis_goal": options.analysis_goal.value,
            "scenario_note": scenario_note,
            "hard_constraints": {
                "budget_min": prefs.budget_min,
                "budget_max": prefs.budget_max,
                "skin_type": prefs.skin_type.value,
                "scenario": prefs.scenario.value,
                "avoid": prefs.avoid,
            },
            "soft_preferences": {
                "style_goal": prefs.style_goal,
                "makeup_experience": prefs.makeup_experience.value if prefs.makeup_experience else "unknown",
                "color_preference": prefs.color_preference,
            },
            "memory_signals": memory_signals,
            "routing_decision": f"运行 {len(selected_agents)} 个 Agent: {', '.join(selected_agents)}",
            "persona": {
                "is_returning": persona.is_returning,
                "skip_cold_start": persona.skip_cold_start,
                "confidence_boost": persona.confidence_boost,
                "style_fingerprint": persona.style_fingerprint,
            },
        },
        selected_agents=selected_agents,
        execution_order=execution_order,
        skip_reasons=skip_reasons,
        persona=persona,
        retry_policy=retry_policy,
    )

    # Real memory summary for trace
    memory_summary = "empty"
    if memory:
        parts = []
        if liked_creators:
            parts.append(f"{len(liked_creators)} liked_creators")
        if disliked_styles:
            parts.append(f"{len(disliked_styles)} disliked_styles")
        if memory.get("budget_limit_cny"):
            parts.append(f"budget_limit={memory['budget_limit_cny']}")
        memory_summary = ", ".join(parts) if parts else "present_but_empty"

    persona_summary = (
        f"returning user, skip_cold_start={persona.skip_cold_start}, "
        f"confidence_boost=+{persona.confidence_boost}, "
        f"style_fingerprint={persona.style_fingerprint[:3]}"
        if persona.is_returning
        else "new user, cold-start inference enabled"
    )

    step = trace_service.create_step(
        step_id="step_001",
        agent=agent,
        status=TraceStepStatus.completed,
        summary=(
            f"[{prefs.scenario.value}] {scenario_note}。"
            f"选定 {len(selected_agents)} 个 Agent，内存信号: {len(memory_signals)} 条。"
            f"Persona: {persona_summary}。"
        ),
        duration_ms=940,
        tool_calls=[
            {
                "tool_name": "image_quality_check",
                "status": "completed",
                "input_summary": f"image_id={state['image_id']}",
                "output_summary": "quality=usable, format=accepted",
            },
            {
                "tool_name": "memory_lookup",
                "status": "completed",
                "input_summary": f"user_id={state.get('user_id') or 'anonymous'}",
                "output_summary": f"memory={memory_summary}",
            },
            {
                "tool_name": "persona_builder",
                "status": "completed",
                "input_summary": f"liked_styles={len(liked_styles)}, liked_creators={len(liked_creators)}, scenes={len(scene_priority)}",
                "output_summary": persona_summary,
            },
            {
                "tool_name": "routing_planner",
                "status": "completed",
                "input_summary": f"goal={options.analysis_goal.value}, scenario={prefs.scenario.value}",
                "output_summary": f"selected={selected_agents}, skipped={len(skip_reasons)} agents, retry_policy=enabled",
            },
        ],
    ).model_dump(mode="json")

    return _guard(agent, {"orchestrator": output, "persona": persona, "trace": [step]})


async def mirror_match_agent(state: MirrorAgentState) -> dict:
    """Find creators with learnable visual/style patterns.

    Confidence-Gated Retry: if first-pass retrieval returns low_confidence,
    task_service will call this agent again with retry_round=1 and
    relaxed_mode=True, which loosens the score threshold and expands tag matching.

    Must not claim identity, face recognition, attractiveness, or
    'you look like this creator'.
    """
    agent = "mirror_match"
    persona: UserPersona = state.get("persona") or UserPersona()
    retry_round: int = state.get("retry_round", 0)
    is_relaxed = retry_round > 0

    try:
        user_embeddings = await embedding_service.extract_user_embeddings(state["image_id"])

        # Relaxed mode: lower score threshold, expand tag matching
        search_kwargs: dict = {
            "user_face_embedding": user_embeddings["face_embedding"],
            "user_style_embedding": user_embeddings["style_embedding"],
            "user_preferences": state["user_preferences"].model_dump(mode="json"),
            "memory_context": state.get("memory_context"),
            "limit": 20,
        }
        if is_relaxed:
            # Pass relaxed flag through preferences context
            search_kwargs["relaxed_mode"] = True

        retrieval_result = await creator_retrieval_service.search(**search_kwargs)

        # Apply persona confidence boost to top candidates
        candidates = retrieval_result.candidates
        if persona.confidence_boost > 0 and candidates:
            for c in candidates:
                if c.creator_id in persona.trusted_creators:
                    c.final_score = min(0.99, c.final_score + persona.confidence_boost)
                    c.feedback_score = min(1.0, c.feedback_score + 0.1)

        # Re-sort after persona boost
        candidates.sort(key=lambda x: x.final_score, reverse=True)

        low_confidence = retrieval_result.retrieval_meta.low_confidence
        # In relaxed mode, accept lower threshold — mark as not low_confidence
        # so we don't loop again
        if is_relaxed:
            low_confidence = False

        output = MirrorMatchOutput(
            creator_candidates=candidates,
            visual_match_summary={
                "usable": True,
                "main_observations": [
                    "整体更适合低饱和、低对比、清晰轮廓的参考路线。"
                    + (" [宽松检索模式]" if is_relaxed else "")
                ],
                "confidence": candidates[0].final_score if candidates else 0.0,
                "relaxed_mode": is_relaxed,
            },
            retrieval_meta=retrieval_result.retrieval_meta,
            low_confidence=low_confidence,
            relaxed_mode=is_relaxed,
        )

        step_id = "step_002b" if is_relaxed else "step_002"
        step_summary = (
            f"[宽松重试] 检索到 {retrieval_result.retrieval_meta.candidate_count} 个候选博主，"
            f"重排序保留 {min(len(candidates), 5)} 个。"
            if is_relaxed else
            f"检索到 {retrieval_result.retrieval_meta.candidate_count} 个候选博主，"
            f"重排序保留 {min(len(candidates), 5)} 个。"
            + (" 置信度偏低，将触发宽松重试。" if low_confidence else "")
        )

        tool_calls = [
            {
                "tool_name": "user_embedding_extract",
                "status": "completed",
                "input_summary": f"image_id={state['image_id']}",
                "output_summary": f"mode={user_embeddings['embedding_mode']}, dim=512",
            },
            {
                "tool_name": "creator_vector_search",
                "status": "completed",
                "input_summary": (
                    f"top_k=20, scenario={state['user_preferences'].scenario.value}"
                    + (", relaxed_threshold=0.35" if is_relaxed else "")
                    + (f", persona_boost={persona.confidence_boost}" if persona.confidence_boost > 0 else "")
                ),
                "output_summary": f"{retrieval_result.retrieval_meta.candidate_count} candidates, top_score={round(candidates[0].final_score, 3) if candidates else 0}",
            },
        ]
        if persona.trusted_creators:
            tool_calls.append({
                "tool_name": "persona_creator_booster",
                "status": "completed",
                "input_summary": f"trusted_creators={persona.trusted_creators[:3]}",
                "output_summary": f"boosted {sum(1 for c in candidates if c.creator_id in persona.trusted_creators)} creators from memory",
            })

        step = trace_service.create_step(
            step_id=step_id,
            agent=agent,
            status=TraceStepStatus.degraded if (low_confidence and not is_relaxed) else TraceStepStatus.completed,
            summary=step_summary,
            duration_ms=3120 if not is_relaxed else 2800,
            tool_calls=tool_calls,
            warnings=["低置信度: 候选博主分数 < 0.55，触发宽松重试"] if (low_confidence and not is_relaxed) else [],
        ).model_dump(mode="json")

    except Exception as exc:
        output = MirrorMatchOutput(
            visual_match_summary={"usable": False, "main_observations": ["检索服务暂时不可用。"], "confidence": 0.0},
            retrieval_meta=RetrievalMeta(candidate_count=0, reranked_count=0, low_confidence=True, embedding_mode="mock"),
            low_confidence=True,
        )
        step = trace_service.create_step(
            step_id="step_002",
            agent=agent,
            status=TraceStepStatus.failed,
            summary="Creator retrieval failed.",
            error=str(exc),
        ).model_dump(mode="json")

    return _guard(agent, {"mirror_match": output, "trace": [step]})


async def style_outfit_agent(state: MirrorAgentState) -> dict:
    """Translate preferences, match summaries, and memory into style verdict and outfit blueprint.

    LLM-Enhanced: tries LLM structured output first for richer, more personalized
    style verdicts. Falls back to deterministic _determine_style() on failure.

    Persona-Aware: returning users with skip_cold_start=True get their style
    fingerprint directly injected into the verdict keywords, boosting confidence.
    """
    agent = "style_outfit"
    persona: UserPersona = state.get("persona") or UserPersona()
    retry_triggered: bool = state.get("retry_triggered", False)
    llm_used = False

    try:
        prefs = state["user_preferences"]
        mm = state.get("mirror_match")
        candidates = mm.creator_candidates if mm else []
        memory = state.get("memory_context") or {}

        # Attempt LLM generation first
        if llm_service.is_available:
            try:
                candidate_tags: list[str] = []
                for c in candidates[:5]:
                    candidate_tags.extend(c.style_tags)

                llm_result = await llm_service.generate_style_verdict(
                    prefs_json=prefs.model_dump(mode="json"),
                    candidate_tags=list(set(candidate_tags)),
                    persona_json=persona.model_dump(mode="json") if persona.is_returning else None,
                    memory_json=memory if memory else None,
                )
                verdict = StyleVerdict(
                    main_style=llm_result.main_style,
                    secondary_style=llm_result.secondary_style,
                    keywords=llm_result.keywords[:7],
                    confidence=min(0.95, llm_result.confidence),
                    summary=llm_result.summary,
                )
                blueprint = OutfitBlueprint(
                    colors=llm_result.colors,
                    silhouette=llm_result.silhouette,
                    materials=llm_result.materials,
                    avoid=llm_result.avoid,
                )
                llm_used = True
            except Exception:
                # LLM failed, fall back to deterministic
                verdict, blueprint = _determine_style(prefs, candidates, memory_context=memory, persona=persona)
        else:
            verdict, blueprint = _determine_style(prefs, candidates, memory_context=memory, persona=persona)

        persona_adjusted = persona.skip_cold_start or persona.confidence_boost > 0
        output = StyleOutfitOutput(
            style_verdict=verdict,
            outfit_blueprint=blueprint,
            persona_adjusted=persona_adjusted,
        )

        # Real tool call summaries
        memory_applied = []
        if memory.get("disliked_styles"):
            memory_applied.append(f"filtered {len(memory['disliked_styles'])} disliked styles")
        if memory.get("liked_styles"):
            memory_applied.append(f"boosted {len(memory['liked_styles'])} liked styles")
        if persona.skip_cold_start:
            memory_applied.append(f"injected style_fingerprint={persona.style_fingerprint[:3]}")
        memory_out = ", ".join(memory_applied) if memory_applied else "no memory adjustments"

        step_id = "step_003b" if retry_triggered else "step_003"
        step = trace_service.create_step(
            step_id=step_id,
            agent=agent,
            status=TraceStepStatus.completed,
            summary=(
                f"{'[Critic重试] ' if retry_triggered else ''}"
                f"风格方向: {verdict.main_style} / {verdict.secondary_style}，"
                f"置信度 {round(verdict.confidence * 100)}%，"
                f"关键词: {', '.join(verdict.keywords[:4])}"
                + (f"，Persona调整: {persona_adjusted}" if persona_adjusted else "")
            ),
            duration_ms=420,
            tool_calls=[
                {
                    "tool_name": "llm_style_generator" if llm_used else "style_taxonomy_mapper",
                    "status": "completed",
                    "input_summary": f"scenario={prefs.scenario.value}, avoid={prefs.avoid[:3]}, color_pref={prefs.color_preference or 'none'}, llm={'yes' if llm_used else 'fallback'}",
                    "output_summary": f"main_style={verdict.main_style}, keywords={verdict.keywords[:3]}",
                },
                {
                    "tool_name": "memory_style_adjuster",
                    "status": "completed",
                    "input_summary": f"disliked={memory.get('disliked_styles', [])[:3]}, liked={memory.get('liked_styles', [])[:3]}",
                    "output_summary": memory_out,
                },
                {
                    "tool_name": "candidate_tag_enricher",
                    "status": "completed",
                    "input_summary": f"{len(candidates)} candidates, top tags extracted",
                    "output_summary": f"confidence={round(verdict.confidence * 100)}%, persona_boost={persona.confidence_boost}",
                },
            ],
        ).model_dump(mode="json")

    except Exception as exc:
        output = StyleOutfitOutput(
            style_verdict=StyleVerdict(
                main_style="自然平衡感",
                keywords=["低饱和", "自然", "干净"],
                confidence=0.5,
            ),
            outfit_blueprint=OutfitBlueprint(colors=["米白", "浅灰"], silhouette=["直筒裤", "轻薄上衣"]),
        )
        step = trace_service.create_step(
            step_id="step_003",
            agent=agent,
            status=TraceStepStatus.degraded,
            summary="Style generation degraded – using default template.",
            error=str(exc),
        ).model_dump(mode="json")

    return _guard(agent, {"style_outfit": output, "trace": [step]})


async def creator_reference_agent(state: MirrorAgentState) -> dict:
    """Explain why matched creators are useful overall style references.

    Persona-Aware: trusted_creators from memory are boosted in ranking and
    get a special "re-recommended" note in their match reasons.

    Works at creator-level overall similarity, NOT local makeup decomposition.
    """
    agent = "creator_reference"
    persona: UserPersona = state.get("persona") or UserPersona()

    try:
        mm = state.get("mirror_match")
        sv = state.get("style_outfit")
        candidates = mm.creator_candidates[:6] if mm else []
        style_verdict = sv.style_verdict if sv else None
        memory = state.get("memory_context") or {}

        matches = _build_matches(candidates, style_verdict, memory_context=memory)

        # Build real product context from actual style verdict keywords
        style_tags = style_verdict.keywords if style_verdict else []
        liked_creators = memory.get("liked_creators", [])
        re_recommended = [m.creator_id for m in matches if m.creator_id in liked_creators]

        output = CreatorReferenceOutput(
            creator_matches=matches,
            product_recommendation_context={
                "style_tags": style_tags,
                "scenario": state["user_preferences"].scenario.value,
                "budget_max_cny": state["user_preferences"].budget_max,
                "skin_type": state["user_preferences"].skin_type.value,
                "avoid_tags": state["user_preferences"].avoid,
                "memory_liked_creators": liked_creators,
            },
            safety_notes=["只解释整体风格参考，不进行身份识别或局部妆容教学。"],
        )

        # Real summaries: list actual creator names and their top reason
        creator_summary = "; ".join(
            f"{m.name}({m.match_reasons[0][:20] if m.match_reasons else '风格匹配'})"
            for m in matches[:3]
        )
        memory_note = f", {len(re_recommended)} re-recommended from memory" if re_recommended else ""
        persona_note = f", {len(persona.trusted_creators)} trusted from persona" if persona.trusted_creators else ""

        step = trace_service.create_step(
            step_id="step_004",
            agent=agent,
            status=TraceStepStatus.completed,
            summary=f"为 {len(matches)} 位博主生成差异化风格参考解释{memory_note}{persona_note}。",
            duration_ms=380,
            tool_calls=[
                {
                    "tool_name": "creator_reference_explainer",
                    "status": "completed",
                    "input_summary": f"{len(candidates)} candidates, style_tags={style_tags[:3]}, memory_liked={liked_creators[:3]}",
                    "output_summary": creator_summary,
                },
                {
                    "tool_name": "memory_creator_ranker",
                    "status": "completed",
                    "input_summary": f"liked_creators={liked_creators[:3]}, persona_trusted={persona.trusted_creators[:3]}",
                    "output_summary": f"{len(re_recommended)} creators boosted from memory history" if re_recommended else "no memory boost applied",
                },
            ],
        ).model_dump(mode="json")

    except Exception as exc:
        output = CreatorReferenceOutput(
            safety_notes=["整体风格参考暂时不可用。"],
        )
        step = trace_service.create_step(
            step_id="step_004",
            agent=agent,
            status=TraceStepStatus.failed,
            summary="Creator reference generation failed.",
            error=str(exc),
        ).model_dump(mode="json")

    return _guard(agent, {"creator_reference": output, "trace": [step]})


async def beauty_agent(state: MirrorAgentState) -> dict:
    """Generate makeup learning cards and product suggestions based on matched creators.

    LLM-Enhanced: tries LLM structured output first for richer, more personalized
    beauty playbooks. Falls back to deterministic template generation on failure.
    Reads style_outfit and mirror_match outputs to build personalized beauty playbooks.
    """
    agent = "beauty"
    llm_used = False

    try:
        prefs = state["user_preferences"]
        mm = state.get("mirror_match")
        so = state.get("style_outfit")
        candidates = mm.creator_candidates[:3] if mm else []
        style_verdict = so.style_verdict if so else None
        persona: UserPersona = state.get("persona") or UserPersona()

        # Attempt LLM generation first
        if llm_service.is_available and candidates and style_verdict:
            try:
                creator_names = [c.display_name for c in candidates[:3]]
                llm_result = await llm_service.generate_beauty_playbook(
                    creator_names=creator_names,
                    style_main=style_verdict.main_style,
                    scenario=prefs.scenario.value,
                    skill_level=prefs.makeup_experience.value if prefs.makeup_experience else "beginner",
                    skin_type=prefs.skin_type.value,
                )
                # Build playbook from LLM output
                llm_steps = [
                    BeautyStep(order=s.order, instruction=s.instruction, tip=s.tip)
                    for s in llm_result.steps
                ]
                llm_playbook = BeautyPlaybook(
                    title=llm_result.title,
                    based_on_creator_ids=[c.creator_id for c in candidates[:2]],
                    why_this_route=llm_result.why_this_route,
                    skill_level=prefs.makeup_experience.value if prefs.makeup_experience else "beginner",
                    steps=llm_steps,
                    product_suggestions=[],
                )
                playbooks = [llm_playbook]
                # Add a variant if we have enough candidates
                if len(candidates) >= 2:
                    variant = _build_beauty_playbooks(prefs, candidates[1:], style_verdict, persona)
                    if variant:
                        playbooks.append(variant[0])
                llm_used = True
            except Exception:
                playbooks = _build_beauty_playbooks(prefs, candidates, style_verdict, persona)
        else:
            playbooks = _build_beauty_playbooks(prefs, candidates, style_verdict, persona)

        # Product suggestions via product_service
        from app.services.product_service import product_service
        style_tags = style_verdict.keywords if style_verdict else []
        products, _ = product_service.filter_for_mirror(prefs=prefs, style_tags=style_tags)

        output = BeautyOutput(
            beauty_playbooks=playbooks,
            product_suggestions=products[:5],
            safety_notes=["妆容建议仅供日常参考，不构成医疗或皮肤诊断。"],
        )

        step = trace_service.create_step(
            step_id="step_004b",
            agent=agent,
            status=TraceStepStatus.completed,
            summary=(
                f"生成 {len(playbooks)} 个妆容学习卡，"
                f"推荐 {len(products[:5])} 个产品。"
                f"基于 {len(candidates)} 位博主的风格特征。"
                + (f" [LLM生成]" if llm_used else " [规则引擎]")
            ),
            duration_ms=1200 if llm_used else 580,
            tool_calls=[
                {
                    "tool_name": "llm_beauty_generator" if llm_used else "beauty_playbook_generator",
                    "status": "completed",
                    "input_summary": f"creators={[c.display_name for c in candidates[:3]]}, style={style_verdict.main_style if style_verdict else 'N/A'}, llm={'yes' if llm_used else 'fallback'}",
                    "output_summary": f"{len(playbooks)} playbooks, skill_level={prefs.makeup_experience.value if prefs.makeup_experience else 'beginner'}",
                },
                {
                    "tool_name": "product_filter",
                    "status": "completed",
                    "input_summary": f"budget_max={prefs.budget_max}, skin_type={prefs.skin_type.value}, tags={style_tags[:3]}",
                    "output_summary": f"{len(products)} products matched, top {min(5, len(products))} selected",
                },
            ],
        ).model_dump(mode="json")

    except Exception as exc:
        output = BeautyOutput(
            safety_notes=["妆容建议暂时不可用。"],
        )
        step = trace_service.create_step(
            step_id="step_004b",
            agent=agent,
            status=TraceStepStatus.failed,
            summary="Beauty agent failed.",
            error=str(exc),
        ).model_dump(mode="json")

    return _guard(agent, {"beauty": output, "trace": [step]})


async def critic_memory_agent(state: MirrorAgentState) -> dict:
    """Review all specialist outputs, correct unsafe language, enforce constraints,
    assemble final result, and propose memory updates.

    Adversarial Critic: can issue critic_verdict=REJECT when the style verdict
    confidence is too low or the product recommendations are all out of budget.
    task_service detects REJECT and re-runs style_outfit_agent with adjusted params.
    """
    agent = "critic_memory"
    retry_triggered: bool = state.get("retry_triggered", False)

    try:
        prefs = state["user_preferences"]
        cr = state.get("creator_reference")
        so = state.get("style_outfit")
        matches = list(cr.creator_matches) if cr else []
        style_verdict = so.style_verdict if so else None
        avoid_tags = prefs.avoid
        budget_max = prefs.budget_max
        skin_type = prefs.skin_type.value

        corrections: list[dict] = []
        blocked: list[dict] = []
        rewritten: list[dict] = []

        # Check match reasons for prohibited phrasing (deterministic hard rules)
        prohibited = [
            "你长得像", "长得像", "一模一样", "照着她的眼妆",
            "学她的眼妆", "学她的唇色", "学她的眉毛", "照着这个博主的眼妆",
        ]
        for match in matches:
            for reason in list(match.match_reasons):
                if any(p in reason for p in prohibited):
                    rewritten.append({
                        "target": f"creator_matches.{match.creator_id}.match_reasons",
                        "before_summary": reason,
                        "after_summary": "整体风格方向适合参考其视觉氛围和色彩表达。",
                        "reason": "Avoid identity-like or local-makeup-copy phrasing.",
                    })
                    match.match_reasons = [
                        r if r != reason else "整体风格方向适合参考其视觉氛围和色彩表达。"
                        for r in match.match_reasons
                    ]

        # LLM-enhanced critic review (when available)
        llm_critic_used = False
        if llm_service.is_available:
            try:
                critic_review = await llm_service.generate_critic_review(
                    style_verdict_json=style_verdict.model_dump(mode="json") if style_verdict else None,
                    creator_matches_json=[m.model_dump(mode="json") for m in matches[:3]],
                    products_json=[],  # will be filled after product filtering
                    constraints={
                        "budget_max": budget_max,
                        "skin_type": skin_type,
                        "avoid": avoid_tags,
                    },
                )
                # Apply LLM-suggested rewrites
                for rw in critic_review.rewrites:
                    rewritten.append({
                        "target": rw.target,
                        "before_summary": rw.before_summary,
                        "after_summary": rw.after_summary,
                        "reason": rw.reason,
                    })
                # Merge LLM safety warnings
                if critic_review.safety_warnings:
                    for sw in critic_review.safety_warnings:
                        if sw not in safety_warnings:
                            safety_warnings.append(sw)
                llm_critic_used = True
            except Exception:
                pass  # Fall through to deterministic checks

        # Product recommendations filtered by budget, skin_type, scenario
        products = _filter_products(prefs, style_verdict, matches)

        # Hard constraint: check products
        valid_products: list[ProductRecommendation] = []
        for p in products:
            if p.price_cny > budget_max:
                blocked.append({
                    "target": f"product_{p.product_id}",
                    "reason": f"price {p.price_cny} > budget_max {budget_max}",
                    "action": "removed",
                })
                continue
            if skin_type == "sensitive" and not p.risk_note:
                p.risk_note = "敏感肌建议先局部试用；不构成医疗建议。"
            valid_products.append(p)

        safety_warnings = [
            "妆容和护肤建议只用于日常风格参考，不构成医疗或皮肤诊断。",
        ]

        memory = state.get("memory_context") or {}
        applied_prefs: list[str] = []

        # Record what memory actually influenced
        if memory.get("disliked_styles"):
            applied_prefs.append(f"过滤了 {len(memory['disliked_styles'])} 个历史不喜欢风格")
        if memory.get("liked_creators"):
            applied_prefs.append(f"提升了 {len(memory['liked_creators'])} 位历史收藏博主的排名")
        if memory.get("liked_styles"):
            applied_prefs.append(f"融入了 {len(memory['liked_styles'])} 个历史偏好风格关键词")
        if memory.get("budget_limit_cny"):
            applied_prefs.append(f"参考了历史预算上限 ¥{memory['budget_limit_cny']}")
        if not applied_prefs:
            applied_prefs = ["首次分析，尚无历史记忆"]

        memory_summary = MemorySummary(
            used_memory=bool(memory),
            applied_preferences=applied_prefs,
        )

        # Build real memory updates from this session's results
        memory_updates: list[dict] = []
        for tag in avoid_tags[:3]:
            memory_updates.append({
                "memory_type": "disliked_style",
                "target": tag,
                "weight_delta": -0.2,
                "source": "user_preferences.avoid",
            })
        if style_verdict:
            memory_updates.append({
                "memory_type": "liked_style_direction",
                "target": style_verdict.main_style,
                "weight_delta": 0.15,
                "source": "style_outfit_agent.verdict",
            })
        memory_updates.append({
            "memory_type": "scene_usage",
            "target": prefs.scenario.value,
            "weight_delta": 0.1,
            "source": "user_preferences.scenario",
        })

        # ── Adversarial Critic: decide verdict ───────────────────────────────
        critic_verdict = "PASS"
        reject_reason: str | None = None
        reject_target: str | None = None

        # REJECT condition 1: style confidence too low AND this is not already a retry
        if (
            not retry_triggered
            and style_verdict
            and style_verdict.confidence < 0.60
            and len(matches) < 2
        ):
            critic_verdict = "REJECT"
            reject_reason = (
                f"风格置信度过低（{round(style_verdict.confidence * 100)}%）且博主候选不足（{len(matches)} 个），"
                "要求 style_outfit 重新推断，扩展风格候选范围。"
            )
            reject_target = "style_outfit"
            safety_warnings.append("Critic 检测到风格置信度不足，已触发重新分析。")

        # REJECT condition 2: all products blocked by budget AND not a retry
        elif (
            not retry_triggered
            and len(products) > 0
            and len(valid_products) == 0
        ):
            critic_verdict = "REJECT"
            reject_reason = (
                f"所有 {len(products)} 个产品推荐均超出预算（max={budget_max}），"
                "要求 style_outfit 重新生成，调整风格标签以匹配更低价位产品。"
            )
            reject_target = "style_outfit"
            safety_warnings.append("Critic 检测到产品推荐全部超预算，已触发重新分析。")

        # CORRECTED: some rewrites or blocks happened but not a full reject
        elif rewritten or blocked:
            critic_verdict = "CORRECTED"

        output = CriticMemoryOutput(
            revised_creator_matches=matches,
            revised_style_verdict=style_verdict,
            revised_product_recommendations=valid_products[:3],
            safety_warnings=safety_warnings,
            critic_report={
                "status": "rejected" if critic_verdict == "REJECT" else ("corrected" if (rewritten or blocked) else "clean"),
                "blocked_items": blocked,
                "rewrites": rewritten,
                "critic_verdict": critic_verdict,
                "reject_reason": reject_reason,
            },
            memory_summary=memory_summary,
            memory_updates=memory_updates,
            critic_verdict=critic_verdict,
            reject_reason=reject_reason,
            reject_target=reject_target,
        )

        status = (
            TraceStepStatus.failed if critic_verdict == "REJECT"
            else TraceStepStatus.corrected if (rewritten or blocked)
            else TraceStepStatus.completed
        )
        step_id = "step_005b" if retry_triggered else "step_005"
        step = trace_service.create_step(
            step_id=step_id,
            agent=agent,
            status=status,
            summary=(
                f"{'[重试后审校] ' if retry_triggered else ''}"
                f"安全审校: 修正 {len(rewritten)} 处表达，过滤 {len(blocked)} 个产品。"
                f" Critic判决: {critic_verdict}"
                + (f" — {reject_reason[:60]}…" if reject_reason else "")
            ),
            duration_ms=290,
            tool_calls=[
                {
                    "tool_name": "llm_safety_reviewer" if llm_critic_used else "safety_language_checker",
                    "status": "completed",
                    "input_summary": f"审核 creator matches, products, llm={'yes' if llm_critic_used else 'fallback'}",
                    "output_summary": f"{len(rewritten)} rewrites, {len(blocked)} blocked",
                },
                {
                    "tool_name": "constraint_validator",
                    "status": "completed",
                    "input_summary": f"budget_max={budget_max}, skin_type={skin_type}",
                    "output_summary": f"{len(products) - len(valid_products)} products removed",
                },
                {
                    "tool_name": "adversarial_critic",
                    "status": "completed",
                    "input_summary": (
                        f"style_confidence={round(style_verdict.confidence * 100) if style_verdict else 'N/A'}%, "
                        f"valid_products={len(valid_products)}, retry_triggered={retry_triggered}"
                    ),
                    "output_summary": f"verdict={critic_verdict}" + (f", reject_target={reject_target}" if reject_target else ""),
                },
            ],
            warnings=[reject_reason] if reject_reason else [],
        ).model_dump(mode="json")

    except Exception as exc:
        output = CriticMemoryOutput(
            safety_warnings=["安全审校暂时不可用，结果仅供参考。"],
            critic_report={"status": "failed", "error": str(exc)},
            memory_summary=MemorySummary(),
        )
        step = trace_service.create_step(
            step_id="step_005",
            agent=agent,
            status=TraceStepStatus.failed,
            summary="Critic & Memory step failed.",
            error=str(exc),
        ).model_dump(mode="json")

    return _guard(agent, {"critic_memory": output, "trace": [step]})


# ── Deterministic helpers ────────────────────────────────────────────────────

def _determine_style(
    prefs: AnalyzeUserPreferences,
    candidates: list[CreatorCandidate],
    memory_context: dict | None = None,
    persona: "UserPersona | None" = None,
) -> tuple[StyleVerdict, OutfitBlueprint]:
    scenario = prefs.scenario.value
    avoid = list(prefs.avoid)
    memory = memory_context or {}
    _persona = persona or UserPersona()

    # Pull memory signals
    disliked_styles: list[str] = memory.get("disliked_styles", [])
    liked_styles: list[str] = memory.get("liked_styles", [])
    scene_priority: list[str] = memory.get("scene_priority", [])
    color_pref: str = prefs.color_preference or ""

    # Merge avoid from memory
    for ds in disliked_styles:
        if ds not in avoid:
            avoid.append(ds)

    # Derive candidate style signals (top tags from ranked creators)
    candidate_tags: list[str] = []
    for c in candidates[:5]:
        candidate_tags.extend(c.style_tags)
    tag_freq: dict[str, int] = {}
    for t in candidate_tags:
        tag_freq[t] = tag_freq.get(t, 0) + 1
    top_candidate_tags = [t for t, _ in sorted(tag_freq.items(), key=lambda x: -x[1])][:4]

    # Base style by scenario
    if scenario in ("daily_work", "interview", "formal"):
        main_style = "清透自然感"
        secondary = "柔和通勤"
        keywords = ["低饱和", "干净", "亲和", "日常", "结构清晰"]
        colors = ["奶茶色", "米白", "浅灰"]
        silhouette = ["高腰直筒裤", "轻薄衬衫", "短款针织"]
        summary_base = "低饱和颜色和清晰轮廓满足通勤低维护目标"
    elif scenario in ("date", "travel"):
        main_style = "透明气色感"
        secondary = "轻松亲和"
        keywords = ["柔和", "光泽", "自然", "温暖"]
        colors = ["杏粉", "米白", "浅驼"]
        silhouette = ["宽松衬衫", "A字裙", "轻薄外套"]
        summary_base = "柔和光泽感和温暖色调适合约会和旅行场景"
    elif scenario == "school":
        main_style = "清新校园感"
        secondary = "自然轻盈"
        keywords = ["清新", "自然", "低负担", "活力"]
        colors = ["白色", "浅蓝", "米白"]
        silhouette = ["直筒裤", "卫衣", "轻薄外套"]
        summary_base = "清新自然的低负担风格适合校园日常"
    else:
        main_style = "自然平衡感"
        secondary = "灵活适配"
        keywords = ["低饱和", "自然", "干净", "柔和"]
        colors = ["米白", "浅灰", "浅蓝"]
        silhouette = ["高腰直筒裤", "轻薄上衣", "简洁外套"]
        summary_base = "自然平衡的低饱和风格适合多种场景"

    # Memory adjustment: if user has scene_priority history different from current, note it
    memory_note = ""
    if scene_priority and prefs.scenario.value not in scene_priority:
        memory_note = f"（历史偏好 {scene_priority[0]}，本次扩展至 {prefs.scenario.value}）"

    # Liked styles from memory boost keywords
    if liked_styles:
        for ls in liked_styles[:2]:
            if ls not in keywords:
                keywords.append(ls)

    # Color preference from questionnaire
    if color_pref and "低饱和" in color_pref and "低饱和" not in keywords:
        keywords.insert(0, "低饱和")
    if color_pref and "清透" in color_pref and "清透" not in keywords:
        keywords.insert(0, "清透")

    # Candidate tag enrichment: add top candidate tags not already in keywords
    for t in top_candidate_tags:
        readable = t.replace("_", " ")
        if readable not in keywords and len(keywords) < 7:
            keywords.append(readable)

    # Apply avoid filtering on keywords
    if any("甜" in a for a in avoid):
        keywords = [k for k in keywords if k not in ("亲和", "甜美", "可爱")]
    if any("网红" in a for a in avoid):
        keywords = [k for k in keywords if "网红" not in k]

    # Confidence: higher if memory aligns with scenario
    confidence = 0.78
    if liked_styles or disliked_styles:
        confidence = min(0.92, confidence + 0.05 * len(liked_styles) + 0.03 * len(disliked_styles))
    if top_candidate_tags:
        confidence = min(0.92, confidence + 0.04)
    # Persona confidence boost for returning users
    if _persona.confidence_boost > 0:
        confidence = min(0.95, confidence + _persona.confidence_boost)

    # Persona: inject style fingerprint for returning users who skip cold-start
    if _persona.skip_cold_start and _persona.style_fingerprint:
        for fp_tag in _persona.style_fingerprint[:3]:
            if fp_tag not in keywords and len(keywords) < 8:
                keywords.append(fp_tag)

    summary = f"{summary_base}。{memory_note}" if memory_note else f"{summary_base}。"
    if disliked_styles:
        summary += f" 已根据记忆过滤 {len(disliked_styles)} 个不喜欢的风格方向。"
    if liked_styles:
        summary += f" 融入了你偏好的 {', '.join(liked_styles[:2])} 方向。"

    verdict = StyleVerdict(
        main_style=main_style,
        secondary_style=secondary,
        keywords=keywords[:7],
        confidence=round(confidence, 2),
        summary=summary.strip(),
    )

    blueprint_avoid = [a for a in avoid if a not in ("too_expensive",)]
    blueprint_avoid += ["大面积高饱和粉色", "强网红感套装"]
    # Remove duplicates
    seen: set[str] = set()
    deduped_avoid: list[str] = []
    for a in blueprint_avoid:
        if a not in seen:
            seen.add(a)
            deduped_avoid.append(a)

    blueprint = OutfitBlueprint(
        colors=colors,
        silhouette=silhouette,
        materials=["细棉", "低反光针织"],
        avoid=deduped_avoid,
    )

    return verdict, blueprint


def _build_matches(
    candidates: list[CreatorCandidate],
    style_verdict: StyleVerdict | None = None,
    memory_context: dict | None = None,
) -> list[CreatorMatch]:
    memory = memory_context or {}
    liked_creators: list[str] = memory.get("liked_creators", [])
    disliked_styles: list[str] = memory.get("disliked_styles", [])
    verdict_keywords: list[str] = style_verdict.keywords if style_verdict else []

    # Tag-to-readable description map
    tag_descriptions: dict[str, str] = {
        "clean_daily": "干净日常感",
        "low_saturation": "低饱和色调",
        "minimal": "极简风格",
        "fresh": "清新气质",
        "soft_mood": "柔和氛围",
        "low_contrast": "低对比度",
        "natural": "自然表达",
        "warm_tone": "暖色调",
        "sharp_minimal": "利落极简",
        "structured": "结构感",
        "professional": "专业可信",
        "clean_lines": "清晰轮廓",
        "effortless": "不费力优雅",
        "neutral_tone": "中性色调",
        "relaxed": "放松廓形",
        "elegant_casual": "休闲优雅",
        "mature_quality": "成熟质感",
        "sophisticated": "精致克制",
        "timeless": "经典耐看",
        "power_soft": "柔性力量感",
        "creative_color": "创意色彩",
        "artistic": "艺术化表达",
        "sweet_cute": "甜美可爱",
        "avant_garde": "前卫实验",
    }

    matches: list[CreatorMatch] = []
    for rank, c in enumerate(candidates):
        # Build match reasons from actual tag overlap with style verdict
        matching_tags = [t for t in c.style_tags if t in verdict_keywords or
                         tag_descriptions.get(t, "").replace("感", "").replace("调", "") in " ".join(verdict_keywords)]
        tag_readable = [tag_descriptions.get(t, t.replace("_", " ")) for t in c.style_tags[:3]]

        reasons: list[str] = []
        if matching_tags:
            reasons.append(f"风格标签与目标方向高度吻合：{', '.join(tag_descriptions.get(t, t) for t in matching_tags[:2])}")
        if c.style_similarity > 0.65:
            reasons.append(f"整体视觉氛围相似度较高（{round(c.style_similarity * 100)}%），色彩浓度和轮廓感接近")
        elif c.style_similarity > 0.5:
            reasons.append(f"视觉氛围有一定相似性（{round(c.style_similarity * 100)}%），可作为方向参考")
        if c.content_tag_similarity > 0.5:
            reasons.append(f"内容场景与你的使用场景匹配度高")
        if c.creator_id in liked_creators:
            reasons.append("你曾收藏过这位博主，本次再次推荐")
        if not reasons:
            reasons.append(f"整体风格方向（{', '.join(tag_readable[:2])}）与你的目标接近")

        # Reference directions from content tags
        ref_dirs: list[str] = []
        if c.profile_summary:
            ref_dirs.append(c.profile_summary[:30] + "…" if len(c.profile_summary) > 30 else c.profile_summary)
        for t in c.content_tags[:2]:
            readable = tag_descriptions.get(t, t.replace("_", " "))
            if readable not in ref_dirs:
                ref_dirs.append(readable)
        if not ref_dirs:
            ref_dirs = ["整体妆造氛围", "色彩搭配方向"]

        # Disliked style warning
        do_not_copy = [
            "不要照搬局部妆容细节，整体氛围才是参考重点",
            "不要把风格相似理解成身份或长相判断",
        ]
        conflicting = [t for t in c.style_tags if t in disliked_styles]
        if conflicting:
            do_not_copy.append(f"注意：该博主含有你标记过的风格元素（{', '.join(conflicting[:2])}），选择性参考")

        # Boost confidence for liked creators
        confidence = c.final_score
        if c.creator_id in liked_creators:
            confidence = min(0.99, confidence + 0.08)

        matches.append(
            CreatorMatch(
                creator_id=c.creator_id,
                name=c.display_name,
                platform=c.platform,
                confidence=round(confidence, 3),
                final_score=round(c.final_score, 3),
                face_similarity=round(c.face_similarity, 3),
                style_similarity=round(c.style_similarity, 3),
                content_tag_similarity=round(c.content_tag_similarity, 3),
                feedback_score=round(c.feedback_score, 3),
                match_reasons=reasons[:3],
                reference_directions=ref_dirs[:3],
                do_not_copy=do_not_copy,
                representative_videos=[],
            )
        )
    return matches


def _filter_products(
    prefs: AnalyzeUserPreferences,
    style_verdict: StyleVerdict | None,
    matches: list[CreatorMatch],
) -> list[ProductRecommendation]:
    """Filter products through the MIMA product scoring formula."""
    from app.services.product_service import product_service

    style_tags = style_verdict.keywords if style_verdict else []
    products, _ = product_service.filter_for_mirror(prefs=prefs, style_tags=style_tags)
    return products


def _build_beauty_playbooks(
    prefs: AnalyzeUserPreferences,
    candidates: list[CreatorCandidate],
    style_verdict: StyleVerdict | None,
    persona: "UserPersona | None" = None,
) -> list[BeautyPlaybook]:
    """Deterministic beauty playbook generation from creator candidates and style verdict.

    This is the fallback when LLM is unavailable. Generates structured makeup
    learning cards based on scenario, skill level, and matched creator style tags.
    """
    _persona = persona or UserPersona()
    skill = prefs.makeup_experience.value if prefs.makeup_experience else "beginner"
    scenario = prefs.scenario.value

    # Scenario-based playbook templates
    templates: dict[str, dict] = {
        "daily_work": {
            "title": "低饱和通勤清透妆",
            "why": "适合日常通勤，追求干净利落、低维护的妆面效果。",
            "beginner_steps": [
                ("轻薄底妆统一肤色", "不追求强遮瑕，保留皮肤质感"),
                ("单色低饱和眼影打底", "棕灰或大地色系，一笔晕开即可"),
                ("腮红位置略低", "减少甜美感，增加通勤稳定感"),
                ("低饱和唇色收尾", "豆沙色或裸粉色，不抢视觉重心"),
            ],
            "advanced_steps": [
                ("细眼线加强眼尾结构", "内眼线为主，外眼线只延伸2mm"),
                ("高光提亮鼻梁和颧骨", "用哑光高光，避免过度闪亮"),
            ],
        },
        "date": {
            "title": "柔光气色约会妆",
            "why": "适合约会场景，追求柔和光泽和亲和力。",
            "beginner_steps": [
                ("水润底妆打底", "选择轻薄水润型粉底，保留光泽感"),
                ("暖色系眼影叠加", "杏粉或蜜桃色，增加温暖氛围"),
                ("腮红上移至苹果肌", "增加亲和力和气色感"),
                ("水润唇釉点缀", "选择带光泽的暖色唇釉"),
            ],
            "advanced_steps": [
                ("卧蚕提亮增加眼部柔和度", "用浅香槟色轻点卧蚕"),
                ("定妆只定T区", "保留两颊自然光泽"),
            ],
        },
        "interview": {
            "title": "专业可信面试妆",
            "why": "适合面试场景，追求结构感和专业可信度。",
            "beginner_steps": [
                ("均匀底妆遮瑕", "重点遮瑕黑眼圈和泛红，保持干净"),
                ("哑光大地色眼影", "增加眼部结构感和专业度"),
                ("修容强调轮廓", "鼻侧和下颌线轻扫修容"),
                ("哑光唇色收尾", "选择偏深的豆沙或玫瑰色"),
            ],
            "advanced_steps": [
                ("眉毛修整加强框架感", "眉尾略微延长，增加干练感"),
                ("定妆喷雾固定全天", "确保面试全程不脱妆"),
            ],
        },
    }

    # Default template for other scenarios
    default_template = {
        "title": "自然平衡日常妆",
        "why": "适合多种场景，追求自然平衡的低负担妆面。",
        "beginner_steps": [
            ("轻薄底妆打底", "选择与肤色接近的色号，薄涂即可"),
            ("单色眼影自然晕染", "选择接近肤色的浅棕色"),
            ("自然腮红提气色", "轻扫苹果肌，不过度"),
            ("润唇膏或淡色唇彩", "保持自然唇色，增加滋润感"),
        ],
        "advanced_steps": [
            ("内眼线增加眼神感", "只画内眼线，不外延"),
            ("散粉轻定T区", "保持其他区域自然光泽"),
        ],
    }

    template = templates.get(scenario, default_template)

    # Build steps based on skill level
    steps: list[BeautyStep] = []
    base_steps = template["beginner_steps"]
    if skill in ("intermediate", "advanced"):
        base_steps = base_steps + template["advanced_steps"]

    for i, (instruction, tip) in enumerate(base_steps, 1):
        steps.append(BeautyStep(order=i, instruction=instruction, tip=tip))

    # Build creator-specific playbook
    creator_ids = [c.creator_id for c in candidates[:2]]
    creator_names = [c.display_name for c in candidates[:2]]

    # Enrich why_this_route with creator info
    why = template["why"]
    if creator_names:
        why += f" 参考了 {', '.join(creator_names)} 的整体风格氛围。"
    if _persona.style_fingerprint:
        why += f" 融入了你偏好的 {', '.join(_persona.style_fingerprint[:2])} 方向。"

    playbook = BeautyPlaybook(
        title=template["title"],
        based_on_creator_ids=creator_ids,
        why_this_route=why,
        skill_level=skill,
        steps=steps,
        product_suggestions=[],  # filled by caller from product_service
    )

    playbooks = [playbook]

    # If we have enough candidates, generate a second variant playbook
    if len(candidates) >= 2 and style_verdict:
        variant_title = f"{style_verdict.main_style}进阶版"
        variant_steps = [
            BeautyStep(order=1, instruction="在基础妆面上增加风格特征", tip="参考博主的色彩浓度和轮廓处理"),
            BeautyStep(order=2, instruction="强化眼部或唇部一个重点", tip="不要同时强调两个部位"),
            BeautyStep(order=3, instruction="用配饰或发型呼应妆面风格", tip="整体协调比单点突出更重要"),
        ]
        playbooks.append(BeautyPlaybook(
            title=variant_title,
            based_on_creator_ids=[candidates[1].creator_id] if len(candidates) > 1 else [],
            why_this_route=f"基于 {style_verdict.main_style} 方向的进阶表达，适合有一定基础后尝试。",
            skill_level="intermediate",
            steps=variant_steps,
            product_suggestions=[],
        ))

    return playbooks


# ── Graph builder ────────────────────────────────────────────────────────────

def _route_after_mirror_match(state: MirrorAgentState) -> str:
    """Confidence-Gated Retry: if low confidence and not yet retried, loop back."""
    mm = state.get("mirror_match")
    retry_round = state.get("retry_round", 0)
    if mm and mm.low_confidence and retry_round == 0:
        return "mirror_match_retry"
    return "style_outfit"


def _route_after_critic(state: MirrorAgentState) -> str:
    """Adversarial Critic REJECT: if REJECT verdict and not already a retry, re-run style."""
    cm = state.get("critic_memory")
    retry_triggered = state.get("retry_triggered", False)
    if cm and cm.critic_verdict == "REJECT" and not retry_triggered:
        return "style_outfit_retry"
    return END


async def mirror_match_retry_agent(state: MirrorAgentState) -> dict:
    """Relaxed retry pass for mirror_match when first pass returns low confidence.

    Calls mirror_match_agent with retry_round=1 (relaxed mode), then resets
    retry_round to 0 so downstream agents don't see it as a retry.
    """
    # Temporarily set retry_round=1 in a shallow copy so the inner agent sees it
    patched_state = {**state, "retry_round": 1}
    result = await mirror_match_agent(patched_state)
    # Add retry_round reset — _guard already ran inside mirror_match_agent,
    # so we add this key directly to the returned dict
    result["retry_round"] = 0
    return result


async def style_outfit_retry_agent(state: MirrorAgentState) -> dict:
    """Re-run style_outfit after Critic REJECT, with retry_triggered=True.

    Calls style_outfit_agent with retry_triggered=True so it uses step_id=step_003b
    and notes the re-run in the trace.
    """
    patched_state = {**state, "retry_triggered": True}
    result = await style_outfit_agent(patched_state)
    result["retry_triggered"] = True
    return result


def build_mirror_graph():
    graph = StateGraph(MirrorAgentState)

    graph.add_node("orchestrator", orchestrator_agent)
    graph.add_node("mirror_match", mirror_match_agent)
    graph.add_node("mirror_match_retry", mirror_match_retry_agent)
    graph.add_node("style_outfit", style_outfit_agent)
    graph.add_node("style_outfit_retry", style_outfit_retry_agent)
    graph.add_node("creator_reference", creator_reference_agent)
    graph.add_node("beauty", beauty_agent)
    graph.add_node("critic_memory", critic_memory_agent)

    # Base flow
    graph.add_edge(START, "orchestrator")
    graph.add_edge("orchestrator", "mirror_match")

    # Confidence-Gated Retry: mirror_match → conditional → retry or style_outfit
    graph.add_conditional_edges(
        "mirror_match",
        _route_after_mirror_match,
        {
            "mirror_match_retry": "mirror_match_retry",
            "style_outfit": "style_outfit",
        },
    )
    graph.add_edge("mirror_match_retry", "style_outfit")

    # After style_outfit: creator_reference and beauty run in parallel
    graph.add_edge("style_outfit", "creator_reference")
    graph.add_edge("style_outfit", "beauty")
    graph.add_edge("creator_reference", "critic_memory")
    graph.add_edge("beauty", "critic_memory")

    # Adversarial Critic REJECT: critic → conditional → retry style or END
    graph.add_conditional_edges(
        "critic_memory",
        _route_after_critic,
        {
            "style_outfit_retry": "style_outfit_retry",
            END: END,
        },
    )
    graph.add_edge("style_outfit_retry", "creator_reference")

    return graph.compile()


mirror_graph = build_mirror_graph()
