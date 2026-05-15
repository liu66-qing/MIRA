"""Task state models for MIRA MVP async task management."""

from enum import Enum

from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    queued = "queued"
    running = "running"
    completed = "completed"
    partial = "partial"
    failed = "failed"
    expired = "expired"


class TaskRecord(BaseModel):
    """Internal task storage record."""
    task_id: str
    status: TaskStatus = TaskStatus.queued
    user_id: str | None = None
    profile_id: str | None = None
    created_at: str
    started_at: str | None = None
    completed_at: str | None = None
    estimated_seconds: int = 20
    result: dict | None = None
    trace: list[dict] = Field(default_factory=list)
    orchestrator_plan: dict | None = None
    critic_corrections: list[dict] = Field(default_factory=list)
    memory_updates: list[dict] = Field(default_factory=list)
    image_ref: dict | None = None
    user_preferences: dict | None = None
    options: dict | None = None
    progress: dict | None = None
    current_agent: str | None = None
    degraded_reason: str | None = None

    def to_progress(self) -> dict:
        if not self.progress:
            return None
        return {
            "completed": self.progress.get("completed", 0),
            "total": self.progress.get("total", 5),
            "message": self.progress.get("message", ""),
        }
