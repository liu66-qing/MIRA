"""Trace service: create and sanitize agent execution traces.

Trace must not contain: raw images, signed URLs, full prompts,
full embeddings, identity claims, or sensitive attributes.
"""

from datetime import UTC, datetime

from app.schemas.mirror import (
    CriticCorrection,
    MemoryUpdate,
    TraceResponse,
    TraceStep,
    TraceStepStatus,
    TraceToolCall,
)


class TraceService:
    @staticmethod
    def _now() -> str:
        return datetime.now(UTC).isoformat().replace("+00:00", "Z")

    def create_step(
        self,
        step_id: str,
        agent: str,
        status: TraceStepStatus = TraceStepStatus.pending,
        summary: str = "",
        tool_calls: list[TraceToolCall] | None = None,
        warnings: list[str] | None = None,
        error: str | None = None,
        started_at: str | None = None,
        duration_ms: int | None = None,
    ) -> TraceStep:
        now = self._now()
        step = TraceStep(
            step_id=step_id,
            agent=agent,
            status=status,
            started_at=started_at or now,
            completed_at=now if status in (TraceStepStatus.completed, TraceStepStatus.degraded, TraceStepStatus.failed) else None,
            duration_ms=duration_ms or 0,
            summary=summary,
            tool_calls=tool_calls or [],
            warnings=warnings or [],
            error=error,
        )
        return step

    def build_trace_response(
        self,
        task_id: str,
        status: str,
        steps: list[dict],
        orchestrator_plan: dict | None = None,
        critic_corrections: list[dict] | None = None,
        memory_updates: list[dict] | None = None,
        started_at: str | None = None,
        completed_at: str | None = None,
    ) -> TraceResponse:
        return TraceResponse(
            task_id=task_id,
            status=status,
            started_at=started_at,
            completed_at=completed_at,
            orchestrator_plan=orchestrator_plan,
            steps=[TraceStep.model_validate(s) for s in steps],
            critic_corrections=[CriticCorrection.model_validate(c) for c in (critic_corrections or [])],
            memory_updates=[MemoryUpdate.model_validate(m) for m in (memory_updates or [])],
        )

    def sanitize_step(self, step: dict) -> dict:
        """Remove forbidden fields from a step dict before persisting."""
        forbidden_keys = {
            "raw_image", "image_bytes", "signed_url", "full_prompt",
            "embedding", "raw_embedding", "face_embedding_vector",
            "style_embedding_vector", "age", "gender", "race", "emotion",
        }
        cleaned = {}
        for k, v in step.items():
            if k in forbidden_keys:
                continue
            if isinstance(v, dict):
                cleaned[k] = self.sanitize_step(v)
            elif isinstance(v, list):
                cleaned[k] = [
                    self.sanitize_step(item) if isinstance(item, dict) else item
                    for item in v
                ]
            else:
                cleaned[k] = v
        return cleaned


trace_service = TraceService()
