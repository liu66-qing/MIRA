"""Task service: orchestrates the MIMA analysis pipeline.

Pipeline runs as a background asyncio task so POST /api/analyze returns immediately.
Frontend polls GET /api/result/{task_id} and sees current_agent update in real time.
"""

import asyncio
from datetime import UTC, datetime
from uuid import uuid4

from app.repositories.task_repository import task_repository
from app.agents.mirror_graph import (
    BeautyOutput,
    CriticMemoryOutput,
    CreatorReferenceOutput,
    MirrorMatchOutput,
    OrchestratorOutput,
    StyleOutfitOutput,
    mirror_graph,
)
from app.schemas.mirror import (
    AnalyzeOptions,
    AnalyzeRequest,
    AnalyzeResponse,
    AnalyzeUserPreferences,
    BeautyAgentResult,
    BeautyPlaybook,
    CreatorMatch,
    MemorySummary,
    MirrorAnalysisResult,
    MirrorFeedbackRequest,
    MirrorFeedbackResponse,
    MemoryUpdateResult,
    OutfitBlueprint,
    ProductRecommendation,
    ProfileResponse,
    ProfileMemory,
    ProfileFavorites,
    ProfileHistoryEntry,
    ProfileSnapshot,
    RepresentativeVideo,
    ResultResponse,
    StyleVerdict,
    TaskStatus,
    TraceResponse,
)
from app.schemas.creators import CreatorCandidate
from app.services.trace_service import trace_service


def _utcnow() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


class TaskService:
    async def create_analyze_task(
        self,
        request: AnalyzeRequest,
        image_id: str,
        image_ref: dict,
    ) -> AnalyzeResponse:
        """Create a task record and immediately return. Pipeline runs in background."""
        prefs = request.user_preferences
        options = request.options

        # 1. Create task record (queued)
        record = task_repository.create_task(
            user_id=request.user_id,
            user_preferences=prefs.model_dump(mode="json"),
            options=options.model_dump(mode="json"),
            image_ref=image_ref,
        )
        task_id = record.task_id

        # 2. Mark running immediately so first poll sees it
        task_repository.update_task(
            task_id,
            status=TaskStatus.running,
            started_at=_utcnow(),
            current_agent="orchestrator",
            progress={"completed": 0, "total": 5, "message": "启动分析流程…"},
        )

        # 3. Fire-and-forget background pipeline
        asyncio.create_task(
            self._run_pipeline_background(
                task_id=task_id,
                image_id=image_id,
                prefs=prefs,
                options=options,
                user_id=request.user_id,
            )
        )

        return AnalyzeResponse(
            task_id=task_id,
            status=TaskStatus.running,
            created_at=record.created_at,
            estimated_seconds=20,
            next_poll_after_ms=800,
            links={
                "result": f"/api/result/{task_id}",
                "trace": f"/api/trace/{task_id}",
            },
            orchestrator_preview={
                "analysis_goal": options.analysis_goal.value,
                "selected_agents": [
                    "orchestrator",
                    "mirror_match",
                    "style_outfit",
                    "creator_reference",
                    "beauty",
                    "critic_memory",
                ],
                "parallel_groups": [
                    ["orchestrator"],
                    ["mirror_match"],
                    ["style_outfit", "creator_reference", "beauty"],
                    ["critic_memory"],
                ],
                "reason": "完整风格分析：博主检索 → 风格/博主参考/美妆并行 → 安全审校。",
            },
        )

    async def _run_pipeline_background(
        self,
        task_id: str,
        image_id: str,
        prefs: AnalyzeUserPreferences,
        options: AnalyzeOptions,
        user_id: str | None = None,
    ) -> None:
        """Run the full agent pipeline in background, updating progress per agent step."""
        try:
            result = await asyncio.wait_for(
                self._run_pipeline(
                    task_id=task_id,
                    image_id=image_id,
                    prefs=prefs,
                    options=options,
                    user_id=user_id,
                ),
                timeout=120.0,  # 2 minute hard cap
            )
            (
                result_data,
                trace_steps,
                orchestrator_plan,
                critic_corrections,
                memory_updates,
            ) = result
            profile_id = f"profile_{uuid4().hex[:24]}"

            # Determine final status: partial if any agent degraded
            final_status = TaskStatus.completed
            degraded_reason = None
            task_record = task_repository.get_task(task_id)
            stored_degraded = getattr(task_record, "degraded_agents", None) or []
            if stored_degraded:
                final_status = TaskStatus.partial
                degraded_reason = f"部分 Agent 降级运行: {', '.join(stored_degraded)}"

            task_repository.update_task(
                task_id,
                status=final_status,
                completed_at=_utcnow(),
                current_agent=None,
                profile_id=profile_id,
                result=result_data,
                trace=trace_steps,
                orchestrator_plan=orchestrator_plan,
                critic_corrections=critic_corrections,
                memory_updates=memory_updates,
                degraded_reason=degraded_reason,
                progress={"completed": 6, "total": 6, "message": "分析完成。"},
            )
            if user_id:
                self._save_profile_snapshot(
                    user_id=user_id,
                    task_id=task_id,
                    profile_id=profile_id,
                    result_data=result_data,
                    prefs=prefs,
                    memory_updates=memory_updates,
                )
        except asyncio.TimeoutError:
            task_repository.update_task(
                task_id,
                status=TaskStatus.failed,
                completed_at=_utcnow(),
                current_agent=None,
                degraded_reason="分析超时（120s），请重试。",
                trace=[],
            )
        except Exception as exc:
            task_repository.update_task(
                task_id,
                status=TaskStatus.failed,
                completed_at=_utcnow(),
                current_agent=None,
                degraded_reason=str(exc),
                trace=[],
            )

    async def _run_pipeline(
        self,
        task_id: str,
        image_id: str,
        prefs: AnalyzeUserPreferences,
        options: AnalyzeOptions,
        user_id: str | None = None,
    ) -> tuple[dict, list[dict], dict | None, list[dict], list[dict]]:
        """Execute agents with parallel groups and structured error recovery.

        Architecture:
          Step 1: orchestrator (sequential — plans routing and builds persona)
          Step 2: mirror_match (sequential — downstream agents depend on it)
          Step 3: style_outfit + creator_reference + beauty (PARALLEL)
          Step 4: critic_memory (sequential — needs all prior outputs)

        Error recovery:
          - Each agent wrapped in _safe_run_agent: failures don't crash the pipeline
          - Degraded agents tracked; final status is 'partial' if any agent failed
          - Confidence-Gated Retry and Adversarial Critic REJECT loops preserved
        """
        from app.agents.mirror_graph import (
            orchestrator_agent,
            mirror_match_agent,
            style_outfit_agent,
            creator_reference_agent,
            beauty_agent,
            critic_memory_agent,
            MirrorAgentState,
            UserPersona,
        )

        stored_profile = task_repository.get_profile(user_id) if user_id else None
        memory_context = stored_profile.get("memory", {}) if stored_profile else None

        # Build initial state
        state: MirrorAgentState = {
            "task_id": task_id,
            "user_id": user_id,
            "image_id": image_id,
            "user_preferences": prefs,
            "options": options,
            "memory_context": memory_context,
            "retry_round": 0,
            "retry_triggered": False,
            "trace": [],
        }

        total_steps = 6  # orchestrator, mirror_match, style_outfit, creator_ref, beauty, critic
        degraded_agents: list[str] = []

        def _update_progress(agent_name: str, step_num: int, msg: str) -> None:
            task_repository.update_task(
                task_id,
                current_agent=agent_name,
                progress={"completed": step_num - 1, "total": total_steps, "message": msg},
            )

        async def _safe_run_agent(agent_fn, agent_name: str, step_num: int, msg: str) -> bool:
            """Run an agent with error recovery. Returns True if successful."""
            _update_progress(agent_name, step_num, msg)
            try:
                update = await agent_fn(state)
                new_trace = update.pop("trace", [])
                state.update(update)
                existing_trace = list(state.get("trace", []))
                state["trace"] = existing_trace + new_trace
                for step in new_trace:
                    sanitized = trace_service.sanitize_step(step)
                    task_repository.append_trace_step(task_id, sanitized)
                return True
            except Exception as exc:
                degraded_agents.append(agent_name)
                error_step = trace_service.create_step(
                    step_id=f"step_{agent_name}_error",
                    agent=agent_name,
                    status="failed",
                    summary=f"{agent_name} failed: {str(exc)[:100]}",
                    error=str(exc),
                ).model_dump(mode="json")
                existing_trace = list(state.get("trace", []))
                state["trace"] = existing_trace + [error_step]
                task_repository.append_trace_step(task_id, trace_service.sanitize_step(error_step))
                return False

        # ── Step 1: Orchestrator (builds persona, plans routing) ──────────────
        await _safe_run_agent(orchestrator_agent, "orchestrator", 1, "整理需求，规划执行路径，构建用户画像…")

        # ── Step 2: Mirror Match (with confidence-gated retry) ────────────────
        success = await _safe_run_agent(mirror_match_agent, "mirror_match", 2, "检索相似风格博主…")

        if success:
            mirror_match = self._coerce_mirror_match(state.get("mirror_match"))
            if mirror_match and mirror_match.low_confidence:
                # Confidence-Gated Retry
                task_repository.update_task(
                    task_id,
                    current_agent="mirror_match",
                    progress={
                        "completed": 2,
                        "total": total_steps,
                        "message": "置信度偏低，启动宽松重试检索…",
                    },
                )
                state["retry_round"] = 1
                await _safe_run_agent(mirror_match_agent, "mirror_match", 2, "宽松模式重试检索博主…")
                state["retry_round"] = 0

        # ── Step 3: Parallel group (style_outfit + creator_reference + beauty) ─
        task_repository.update_task(
            task_id,
            current_agent="style_outfit",
            progress={"completed": 2, "total": total_steps, "message": "并行分析风格、博主参考和美妆建议…"},
        )

        async def _run_style():
            return await _safe_run_agent(style_outfit_agent, "style_outfit", 3, "建立风格坐标和穿搭方向…")

        async def _run_creator_ref():
            return await _safe_run_agent(creator_reference_agent, "creator_reference", 4, "生成博主参考解释…")

        async def _run_beauty():
            return await _safe_run_agent(beauty_agent, "beauty", 5, "生成妆容学习卡和产品建议…")

        # Run all three in parallel — failures don't block each other
        await asyncio.gather(_run_style(), _run_creator_ref(), _run_beauty(), return_exceptions=True)

        # ── Step 4: Critic & Memory (with REJECT → re-run loop) ──────────────
        await _safe_run_agent(critic_memory_agent, "critic_memory", 6, "安全审校，写入记忆…")

        critic_memory = self._coerce_critic_memory(state.get("critic_memory"))
        if critic_memory.critic_verdict == "REJECT" and critic_memory.reject_target == "style_outfit":
            # Adversarial Critic REJECT: re-run style_outfit then creator_reference then critic
            task_repository.update_task(
                task_id,
                current_agent="style_outfit",
                progress={
                    "completed": 5,
                    "total": total_steps,
                    "message": f"Critic 要求重新分析风格方向：{(critic_memory.reject_reason or '')[:40]}…",
                },
            )
            state["retry_triggered"] = True
            await _safe_run_agent(style_outfit_agent, "style_outfit", 6, "Critic重试：重新推断风格方向…")
            await _safe_run_agent(creator_reference_agent, "creator_reference", 6, "Critic重试：重新生成博主参考…")
            await _safe_run_agent(critic_memory_agent, "critic_memory", 6, "Critic重试：最终审校…")

        # ── Assemble final result ─────────────────────────────────────────────
        orchestrator = self._coerce_orchestrator(state.get("orchestrator"))
        mirror_match = self._coerce_mirror_match(state.get("mirror_match"))
        style_outfit = self._coerce_style_outfit(state.get("style_outfit"))
        creator_reference = self._coerce_creator_reference(state.get("creator_reference"))
        beauty_output = self._coerce_beauty(state.get("beauty"))
        critic_memory = self._coerce_critic_memory(state.get("critic_memory"))

        steps = [
            trace_service.sanitize_step(step)
            for step in state.get("trace", [])
        ]

        style_verdict = (
            critic_memory.revised_style_verdict
            or (style_outfit.style_verdict if style_outfit else None)
        )
        outfit_blueprint = style_outfit.outfit_blueprint if style_outfit else None
        creator_matches = (
            critic_memory.revised_creator_matches
            or (creator_reference.creator_matches if creator_reference else [])
        )
        products = critic_memory.revised_product_recommendations

        representative_videos = [
            video
            for match in creator_matches
            for video in match.representative_videos
        ][:6]

        # Beauty playbooks from beauty agent
        beauty_playbooks = beauty_output.beauty_playbooks if beauty_output else []

        result = MirrorAnalysisResult(
            style_verdict=style_verdict,
            creator_matches=creator_matches[:6],
            outfit_blueprint=outfit_blueprint,
            beauty_playbooks=beauty_playbooks,
            representative_videos=representative_videos,
            product_recommendations=products[:3],
            safety_warnings=critic_memory.safety_warnings,
            memory_summary=critic_memory.memory_summary,
        )

        if mirror_match and mirror_match.low_confidence and not creator_matches:
            result.safety_warnings.append("博主候选置信度较低，本次仅保留风格方向作为参考。")

        orchestrator_plan = orchestrator.model_dump(mode="json") if orchestrator else None
        critic_report = critic_memory.critic_report or {}
        critic_corrections = [
            {
                "target": r.get("target", "unknown"),
                "before_summary": r.get("before_summary", ""),
                "after_summary": r.get("after_summary", ""),
                "reason": r.get("reason", ""),
            }
            for r in critic_report.get("rewrites", [])
        ]
        memory_updates = list(critic_memory.memory_updates)

        # Store degraded_agents in task record for frontend visibility
        if degraded_agents:
            task_repository.update_task(task_id, degraded_agents=degraded_agents)

        return (
            result.model_dump(mode="json"),
            steps,
            orchestrator_plan,
            critic_corrections,
            memory_updates,
        )

    # ── Private helpers ──────────────────────────────────────────────────────

    @staticmethod
    def _coerce_orchestrator(value) -> OrchestratorOutput | None:
        if value is None:
            return None
        return value if isinstance(value, OrchestratorOutput) else OrchestratorOutput.model_validate(value)

    @staticmethod
    def _coerce_mirror_match(value) -> MirrorMatchOutput | None:
        if value is None:
            return None
        return value if isinstance(value, MirrorMatchOutput) else MirrorMatchOutput.model_validate(value)

    @staticmethod
    def _coerce_style_outfit(value) -> StyleOutfitOutput | None:
        if value is None:
            return None
        return value if isinstance(value, StyleOutfitOutput) else StyleOutfitOutput.model_validate(value)

    @staticmethod
    def _coerce_creator_reference(value) -> CreatorReferenceOutput | None:
        if value is None:
            return None
        return value if isinstance(value, CreatorReferenceOutput) else CreatorReferenceOutput.model_validate(value)

    @staticmethod
    def _coerce_critic_memory(value) -> CriticMemoryOutput:
        if value is None:
            return CriticMemoryOutput(
                safety_warnings=["安全审校未返回结果，本次结果仅供参考。"],
                memory_summary=MemorySummary(),
            )
        return value if isinstance(value, CriticMemoryOutput) else CriticMemoryOutput.model_validate(value)

    @staticmethod
    def _coerce_beauty(value) -> BeautyOutput | None:
        if value is None:
            return None
        return value if isinstance(value, BeautyOutput) else BeautyOutput.model_validate(value)

    def _save_profile_snapshot(
        self,
        user_id: str,
        task_id: str,
        profile_id: str,
        result_data: dict,
        prefs: AnalyzeUserPreferences,
        memory_updates: list[dict] | None = None,
    ) -> None:
        result = MirrorAnalysisResult.model_validate(result_data)
        style_verdict = result.style_verdict
        summary = None
        if style_verdict:
            summary = " + ".join(
                item for item in [style_verdict.main_style, style_verdict.secondary_style] if item
            )
        created_at = _utcnow()
        current_profile = {
            "profile_id": profile_id,
            "task_id": task_id,
            "created_at": created_at,
            "style_verdict": style_verdict.model_dump(mode="json") if style_verdict else None,
        }

        # Load existing memory and ACCUMULATE rather than overwrite
        stored = task_repository.get_profile(user_id) or {}
        existing_memory: dict = stored.get("memory", {})

        # Merge disliked_styles (union)
        existing_disliked: list[str] = existing_memory.get("disliked_styles", [])
        new_disliked = list(set(existing_disliked) | set(prefs.avoid))

        # Merge liked_styles from style verdict
        existing_liked: list[str] = existing_memory.get("liked_styles", [])
        if style_verdict and style_verdict.main_style not in existing_liked:
            existing_liked = existing_liked + [style_verdict.main_style]

        # Merge scene_priority (most recent first, keep up to 5)
        existing_scenes: list[str] = existing_memory.get("scene_priority", [])
        if prefs.scenario.value in existing_scenes:
            existing_scenes.remove(prefs.scenario.value)
        scene_priority = [prefs.scenario.value] + existing_scenes[:4]

        # Apply memory_updates from critic agent
        if memory_updates:
            for upd in memory_updates:
                if upd.get("memory_type") == "liked_style_direction":
                    target = upd.get("target", "")
                    if target and target not in existing_liked:
                        existing_liked.append(target)

        memory = {
            "liked_styles": existing_liked[:10],
            "disliked_styles": new_disliked[:15],
            "liked_creators": existing_memory.get("liked_creators", []),
            "budget_limit_cny": prefs.budget_max,
            "scene_priority": scene_priority,
            "skin_type": prefs.skin_type.value,
        }

        task_repository.save_profile(
            user_id,
            {
                "current_profile": current_profile,
                "history_entry": {
                    "task_id": task_id,
                    "profile_id": profile_id,
                    "created_at": created_at,
                    "summary": summary,
                },
                "memory": memory,
            },
        )

    def _generate_style_direction(
        self,
        prefs: AnalyzeUserPreferences,
        candidates: list[CreatorCandidate],
    ) -> tuple[StyleVerdict, OutfitBlueprint]:
        """Deterministic style direction from preferences and candidate tags."""
        all_tags: list[str] = []
        for c in candidates:
            all_tags.extend(c.style_tags)

        # Simple heuristic: most common style direction from candidates
        tag_counts: dict[str, int] = {}
        for t in all_tags:
            tag_counts[t] = tag_counts.get(t, 0) + 1
        top_tags = sorted(tag_counts, key=tag_counts.get, reverse=True)[:5]

        scenario = prefs.scenario.value
        if scenario in ("daily_work", "interview", "formal"):
            main_style = "清透自然感"
            secondary = "柔和通勤"
            keywords = ["低饱和", "干净", "亲和", "日常", "结构清晰"]
            colors = ["奶茶色", "米白", "浅灰", "深蓝"]
        elif scenario in ("date", "travel"):
            main_style = "透明气色感"
            secondary = "轻松亲和"
            keywords = ["柔和", "光泽", "自然", "温暖"]
            colors = ["杏粉", "米白", "浅驼"]
        else:
            main_style = "自然平衡感"
            secondary = "灵活适配"
            keywords = top_tags[:5] if top_tags else ["低饱和", "自然", "干净", "柔和"]
            colors = ["米白", "浅灰", "浅蓝"]

        verdict = StyleVerdict(
            main_style=main_style,
            secondary_style=secondary,
            keywords=keywords,
            confidence=0.78,
            summary="用低饱和颜色和清晰轮廓能满足通勤、低维护和不甜美的目标。",
        )

        blueprint = OutfitBlueprint(
            colors=colors,
            silhouette=["高腰直筒裤", "轻薄衬衫", "短款针织"],
            materials=["细棉", "低反光针织"],
            avoid=["大面积高饱和粉色", "强网红感套装"],
        )

        return verdict, blueprint

    def _build_creator_matches(self, candidates: list[CreatorCandidate]) -> list[CreatorMatch]:
        """Build user-facing CreatorMatch from ranked candidates."""
        matches: list[CreatorMatch] = []
        for c in candidates:
            match = CreatorMatch(
                creator_id=c.creator_id,
                name=c.display_name,
                platform=c.platform,
                confidence=c.final_score,
                final_score=c.final_score,
                face_similarity=c.face_similarity,
                style_similarity=c.style_similarity,
                content_tag_similarity=c.content_tag_similarity,
                feedback_score=c.feedback_score,
                match_reasons=[
                    "整体视觉氛围和用户目标方向接近",
                    "适合参考其整体风格表达和色彩浓度",
                ],
                reference_directions=[
                    "整体妆造氛围",
                    "低饱和色彩搭配",
                    "日常穿搭色系",
                ],
                do_not_copy=[
                    "不要照搬局部妆容细节",
                    "不要把相似理解成身份或长相判断",
                ],
                representative_videos=[],
            )
            matches.append(match)
        return matches

    def _recommend_products(
        self,
        prefs: AnalyzeUserPreferences,
        style_verdict: StyleVerdict,
        candidates: list[CreatorCandidate],
    ) -> list[ProductRecommendation]:
        """Generate filtered product recommendations."""
        from app.services.product_service import product_service

        products, _ = product_service.filter_for_mirror(
            prefs=prefs,
            style_tags=style_verdict.keywords,
        )
        return products

    # ── Result / Trace retrieval ─────────────────────────────────────────────

    def get_result(self, task_id: str) -> ResultResponse | None:
        record = task_repository.get_task(task_id)
        if not record:
            return None

        if record.status in (TaskStatus.queued, TaskStatus.running):
            progress = record.to_progress()
            return ResultResponse(
                task_id=record.task_id,
                status=record.status,
                current_agent=record.current_agent,
                progress=progress,
            )

        if record.status == TaskStatus.completed:
            result = MirrorAnalysisResult.model_validate(record.result) if record.result else None
            return ResultResponse(
                task_id=record.task_id,
                status=record.status,
                profile_id=record.profile_id,
                completed_at=record.completed_at,
                result=result,
                links={
                    "trace": f"/api/trace/{record.task_id}",
                    "profile": f"/api/profile/{record.user_id or 'anonymous'}",
                },
            )

        if record.status == TaskStatus.partial:
            result = MirrorAnalysisResult.model_validate(record.result) if record.result else None
            return ResultResponse(
                task_id=record.task_id,
                status=record.status,
                result=result,
                degraded_reason=record.degraded_reason,
                links={"trace": f"/api/trace/{record.task_id}"},
            )

        return ResultResponse(
            task_id=record.task_id,
            status=record.status,
            degraded_reason=record.degraded_reason or "Task failed.",
        )

    def get_trace(self, task_id: str) -> TraceResponse | None:
        record = task_repository.get_task(task_id)
        if not record:
            return None
        return trace_service.build_trace_response(
            task_id=record.task_id,
            status=record.status.value if hasattr(record.status, 'value') else str(record.status),
            steps=record.trace or [],
            orchestrator_plan=record.orchestrator_plan,
            critic_corrections=record.critic_corrections,
            memory_updates=record.memory_updates,
            started_at=record.started_at,
            completed_at=record.completed_at,
        )

    # ── Feedback ─────────────────────────────────────────────────────────────

    def submit_feedback(self, feedback: MirrorFeedbackRequest) -> MirrorFeedbackResponse:
        if not task_repository.get_task(feedback.task_id):
            raise KeyError(feedback.task_id)

        now = _utcnow()

        store_data = {
            "user_id": feedback.user_id,
            "task_id": feedback.task_id,
            "target_type": feedback.target_type.value,
            "target_id": feedback.target_id,
            "event_type": feedback.event_type.value,
            "reason": feedback.reason,
            "created_at": now,
        }
        feedback_id = task_repository.add_feedback(store_data)

        memory_update = MemoryUpdateResult(
            applied=bool(feedback.user_id and feedback.target_id),
            memory_type=f"{feedback.event_type.value}d_{feedback.target_type.value}",
            target=feedback.target_id or "unknown",
            weight_delta=0.25 if feedback.event_type.value == "like" else -0.15,
            message="已记住您的偏好。" if feedback.user_id else "匿名反馈已保存；登录后可形成长期记忆。",
        )

        if feedback.user_id:
            stored = task_repository.get_profile(feedback.user_id) or {}
            memory = stored.get("memory", {})
            favorites = stored.get("favorites", {"creators": [], "outfits": [], "products": []})
            if feedback.target_type.value == "creator" and feedback.target_id:
                liked_creators = set(memory.get("liked_creators", []))
                if feedback.event_type.value in ("like", "save"):
                    liked_creators.add(feedback.target_id)
                    favorites.setdefault("creators", [])
                    if feedback.target_id not in favorites["creators"]:
                        favorites["creators"].append(feedback.target_id)
                elif feedback.event_type.value == "dislike":
                    liked_creators.discard(feedback.target_id)
                memory["liked_creators"] = sorted(liked_creators)
            task_repository.save_profile(
                feedback.user_id,
                {
                    "memory": memory,
                    "favorites": favorites,
                },
            )

        return MirrorFeedbackResponse(
            feedback_id=feedback_id,
            task_id=feedback.task_id,
            created_at=now,
            memory_update=memory_update,
        )

    # ── Profile ──────────────────────────────────────────────────────────────

    def get_profile(self, user_id: str) -> ProfileResponse | None:
        stored = task_repository.get_profile(user_id)
        if not stored:
            return None
        else:
            history = [
                ProfileHistoryEntry.model_validate(h)
                for h in stored.get("history", [])
            ][-10:]
            memory = ProfileMemory.model_validate(stored.get("memory", {}))
            favorites = ProfileFavorites.model_validate(stored.get("favorites", {}))
            cp = stored.get("current_profile")
            current_profile = ProfileSnapshot.model_validate(cp) if cp else None

        return ProfileResponse(
            user_id=user_id,
            current_profile=current_profile,
            memory=memory,
            favorites=favorites,
            history=history,
        )


task_service = TaskService()
