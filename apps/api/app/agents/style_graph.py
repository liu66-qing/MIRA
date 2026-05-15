import operator
from datetime import UTC, datetime
from typing import Annotated, TypedDict
from uuid import UUID

from langgraph.graph import END, START, StateGraph

from app.schemas.style import (
    AestheticCoordinates,
    ImageAsset,
    ImageSignals,
    ProductAgentOutput,
    ProfileAgentOutput,
    QAWriterAgentOutput,
    Questionnaire,
    RetrievalAgentOutput,
    StyleAgentOutput,
    StyleProfile,
    TraceEvent,
)
from app.services.llm_service import llm_service
from app.services.product_service import product_service
from app.services.retrieval_service import retrieval_service


class MiraGraphState(TypedDict, total=False):
    session_id: UUID
    questionnaire: Questionnaire
    image_asset: ImageAsset
    image_signals: ImageSignals
    profile_agent: ProfileAgentOutput
    style_agent: StyleAgentOutput
    retrieval_agent: RetrievalAgentOutput
    product_agent: ProductAgentOutput
    qa_writer_agent: QAWriterAgentOutput
    trace: Annotated[list[dict], operator.add]


OWNED_KEYS = {
    "ProfileAgent": "profile_agent",
    "StyleAgent": "style_agent",
    "RetrievalAgent": "retrieval_agent",
    "ProductAgent": "product_agent",
    "QAWriterAgent": "qa_writer_agent",
}


def _trace(agent: str, message: str) -> dict:
    return TraceEvent(
        agent=agent,
        status="ok",
        message=message,
        owned_key=OWNED_KEYS[agent],
        at=datetime.now(UTC),
    ).model_dump(mode="json")


def _guard(agent: str, update: dict) -> dict:
    allowed = {OWNED_KEYS[agent], "trace"}
    illegal = set(update) - allowed
    if illegal:
        raise ValueError(f"{agent} attempted to write unowned state keys: {sorted(illegal)}")
    return update


async def profile_agent(state: MiraGraphState) -> dict:
    questionnaire = state["questionnaire"]
    image_signals = state["image_signals"]

    def fallback() -> ProfileAgentOutput:
        return ProfileAgentOutput(
            persona=f"{questionnaire.scenario.value} 场景下的清晰低负担审美",
            aesthetic_coordinates=AestheticCoordinates(
                contrast=image_signals.contrast_level,
                softness="balanced",
                maturity="balanced",
                brightness="muted" if questionnaire.color_preference == "muted" else "balanced",
                structure="defined" if questionnaire.scenario.value in {"interview", "formal"} else "balanced",
            ),
            skin_context=f"{questionnaire.skin_type.value} 肤质优先考虑舒适度与持妆稳定，不提供诊断或治疗建议。",
            evidence=[
                f"目标：{questionnaire.style_goal}",
                f"场景：{questionnaire.scenario.value}",
                f"肤质：{questionnaire.skin_type.value}",
                f"图像信号：{image_signals.contrast_level} contrast",
            ],
            guardrails=[
                "护肤内容只做日常护理建议，不判断疾病或治疗方案。",
                "所有产品必须通过预算、肤质和场景硬过滤。",
            ],
        )

    prompt = f"Create ProfileAgent JSON for MIRA. Questionnaire={questionnaire.model_dump_json()} ImageSignals={image_signals.model_dump_json()}"
    output = await llm_service.structured_output(ProfileAgentOutput, prompt, fallback)
    return _guard("ProfileAgent", {"profile_agent": output, "trace": [_trace("ProfileAgent", "Built aesthetic coordinates and safety guardrails.")]})


async def style_agent(state: MiraGraphState) -> dict:
    questionnaire = state["questionnaire"]
    profile = state["profile_agent"]

    def fallback() -> StyleAgentOutput:
        avoid = list(dict.fromkeys([*questionnaire.avoid, "厚重遮瑕叠加", "高饱和大面积彩色眼影", "忽略场景的强烈香氛产品"]))
        return StyleAgentOutput(
            makeup_logic=[
                "先统一肤色和眉眼秩序，再决定色彩强度。",
                "底妆保持可见皮肤纹理，避免把风格做成面具感。",
                f"围绕 {profile.aesthetic_coordinates.contrast} contrast 调整眼唇对比。",
            ],
            hair_logic=[
                "发型轮廓服务于面部秩序，不用过多碎发制造杂讯。",
                f"偏好 {questionnaire.hair_preference}，优先低维护线条。",
            ],
            outfit_logic=[
                "服装颜色与唇颊保持同一冷暖方向。",
                "上半身材质控制反光度，让脸部成为第一视觉焦点。",
            ],
            avoid_list=avoid[:8],
        )

    prompt = f"Create StyleAgent JSON. Profile={profile.model_dump_json()} Questionnaire={questionnaire.model_dump_json()}"
    output = await llm_service.structured_output(StyleAgentOutput, prompt, fallback)
    return _guard("StyleAgent", {"style_agent": output, "trace": [_trace("StyleAgent", "Converted profile signals into makeup, hair, outfit, and avoid logic.")]})


async def retrieval_agent(state: MiraGraphState) -> dict:
    questionnaire = state["questionnaire"]
    style = state["style_agent"]
    keywords = [*style.makeup_logic, *style.outfit_logic]
    paths = retrieval_service.get_reference_paths(questionnaire, keywords)
    output = RetrievalAgentOutput(reference_paths=paths)
    return _guard("RetrievalAgent", {"retrieval_agent": output, "trace": [_trace("RetrievalAgent", "Selected three seed reference paths with citations.")]})


async def product_agent(state: MiraGraphState) -> dict:
    questionnaire = state["questionnaire"]
    products, rejected = product_service.hard_filter(questionnaire)
    if not products:
        products, rejected = product_service.hard_filter(
            questionnaire.model_copy(update={"budget_min": 0, "budget_max": max(questionnaire.budget_max, 200)})
        )
    output = ProductAgentOutput(
        filter_summary=f"预算 {questionnaire.budget_min}-{questionnaire.budget_max} CNY，肤质 {questionnaire.skin_type.value}，场景 {questionnaire.scenario.value}",
        product_map=products,
        rejected_count=rejected,
    )
    return _guard("ProductAgent", {"product_agent": output, "trace": [_trace("ProductAgent", "Applied budget, skin type, and scenario hard filters.")]})


async def qa_writer_agent(state: MiraGraphState) -> dict:
    profile = state["profile_agent"]
    style = state["style_agent"]
    retrieval = state["retrieval_agent"]
    products = state["product_agent"]

    output = QAWriterAgentOutput(
        style_profile=StyleProfile(
            session_id=state["session_id"],
            aesthetic_coordinates=profile.aesthetic_coordinates,
            makeup_logic=style.makeup_logic,
            reference_paths=retrieval.reference_paths,
            product_map=products.product_map,
            avoid_list=style.avoid_list,
            skincare_safety_note="MIRA 只提供非医疗的日常护肤与妆容搭配建议；如有皮肤疼痛、感染、严重过敏或持续症状，应咨询专业医生。",
            summary=f"{profile.persona}。核心逻辑是用清晰的结构和克制色彩解释为什么这些妆容、发型、穿搭和产品适合你。",
        )
    )
    output = QAWriterAgentOutput.model_validate(output.model_dump())
    return _guard("QAWriterAgent", {"qa_writer_agent": output, "trace": [_trace("QAWriterAgent", "Assembled final Style Profile and safety copy.")]})


def build_graph():
    graph = StateGraph(MiraGraphState)
    graph.add_node("profile_agent", profile_agent)
    graph.add_node("style_agent", style_agent)
    graph.add_node("retrieval_agent", retrieval_agent)
    graph.add_node("product_agent", product_agent)
    graph.add_node("qa_writer_agent", qa_writer_agent)
    graph.add_edge(START, "profile_agent")
    graph.add_edge("profile_agent", "style_agent")
    graph.add_edge("style_agent", "retrieval_agent")
    graph.add_edge("retrieval_agent", "product_agent")
    graph.add_edge("product_agent", "qa_writer_agent")
    graph.add_edge("qa_writer_agent", END)
    return graph.compile()


mira_graph = build_graph()
