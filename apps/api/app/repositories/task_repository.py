"""Task repository: local JSON persistence for MIRA analysis tasks.

Stores tasks, results, and traces in a local JSON file.
MVP uses sync file I/O; async wrappers match the service contract.
"""

import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from app.core.config import get_settings
from app.schemas.tasks import TaskRecord, TaskStatus


class TaskRepository:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.path = Path(self.settings.data_dir) / "task_store.json"
        self._ensure_store()

    def _ensure_store(self) -> None:
        if not self.path.exists():
            self.path.write_text(
                json.dumps(
                    {"tasks": {}, "feedback_events": [], "profiles": {}},
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

    def _read(self) -> dict:
        payload = json.loads(self.path.read_text(encoding="utf-8"))
        payload.setdefault("tasks", {})
        payload.setdefault("feedback_events", [])
        payload.setdefault("profiles", {})
        return payload

    def _write(self, payload: dict) -> None:
        self.path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, default=str),
            encoding="utf-8",
        )

    def create_task(
        self,
        user_id: str | None = None,
        user_preferences: dict | None = None,
        options: dict | None = None,
        image_ref: dict | None = None,
    ) -> TaskRecord:
        now = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        task_id = f"task_{uuid4().hex[:24]}"

        record = TaskRecord(
            task_id=task_id,
            status=TaskStatus.queued,
            user_id=user_id,
            created_at=now,
            user_preferences=user_preferences,
            options=options,
            image_ref=image_ref,
            trace=[],
            progress={"completed": 0, "total": 5, "message": "Task accepted."},
        )

        store = self._read()
        store["tasks"][task_id] = record.model_dump(mode="json")
        self._write(store)
        return record

    def get_task(self, task_id: str) -> TaskRecord | None:
        store = self._read()
        data = store["tasks"].get(task_id)
        if not data:
            return None
        return TaskRecord.model_validate(data)

    def update_task(self, task_id: str, **fields) -> TaskRecord | None:
        store = self._read()
        data = store["tasks"].get(task_id)
        if not data:
            return None
        data.update(fields)
        store["tasks"][task_id] = data
        self._write(store)
        return TaskRecord.model_validate(data)

    def set_result(self, task_id: str, result: dict) -> TaskRecord | None:
        return self.update_task(task_id, result=result)

    def set_trace(self, task_id: str, trace: list[dict]) -> TaskRecord | None:
        return self.update_task(task_id, trace=trace)

    def append_trace_step(self, task_id: str, step: dict) -> TaskRecord | None:
        from app.services.trace_service import trace_service

        store = self._read()
        data = store["tasks"].get(task_id)
        if not data:
            return None
        trace = data.get("trace", [])
        trace.append(trace_service.sanitize_step(step))
        data["trace"] = trace
        store["tasks"][task_id] = data
        self._write(store)
        return TaskRecord.model_validate(data)

    def add_feedback(self, feedback: dict) -> str:
        store = self._read()
        feedback_id = feedback.get("feedback_id") or f"feedback_{uuid4().hex[:24]}"
        feedback["feedback_id"] = feedback_id
        store.setdefault("feedback_events", []).append(feedback)
        self._write(store)
        return feedback_id

    def get_profile(self, user_id: str) -> dict | None:
        store = self._read()
        profiles = store.setdefault("profiles", {})
        return profiles.get(user_id)

    def save_profile(self, user_id: str, profile_data: dict) -> None:
        store = self._read()
        profiles = store.setdefault("profiles", {})
        if user_id not in profiles:
            profiles[user_id] = {
                "history": [],
                "memory": {},
                "favorites": {"creators": [], "outfits": [], "products": []},
            }
        p = profiles[user_id]
        p.setdefault("history", []).append(profile_data.get("history_entry", {}))
        if "memory" in profile_data:
            p["memory"] = profile_data["memory"]
        if "current_profile" in profile_data:
            p["current_profile"] = profile_data["current_profile"]
        if "favorites" in profile_data:
            p["favorites"] = profile_data["favorites"]
        store["profiles"][user_id] = p
        self._write(store)


task_repository = TaskRepository()
