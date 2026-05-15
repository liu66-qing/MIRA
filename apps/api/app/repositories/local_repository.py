import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from app.core.config import get_settings
from app.schemas.style import FeedbackRequest, FeedbackResponse, ProfileRunResponse


class LocalRepository:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.path = Path(self.settings.data_dir) / "runtime_store.json"

    def _read(self) -> dict:
        if not self.path.exists():
            return {"style_sessions": [], "style_profiles": [], "feedback_events": []}
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _write(self, payload: dict) -> None:
        self.path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    def save_profile_run(self, run: ProfileRunResponse) -> None:
        store = self._read()
        store["style_sessions"].append(
            {
                "id": str(run.session_id),
                "image_asset": run.image_asset.model_dump(mode="json"),
                "image_signals": run.image_signals.model_dump(mode="json"),
                "created_at": datetime.now(UTC).isoformat(),
            }
        )
        store["style_profiles"].append(run.profile.model_dump(mode="json"))
        self._write(store)

    def add_feedback(self, request: FeedbackRequest) -> FeedbackResponse:
        event = FeedbackResponse(id=uuid4(), session_id=request.session_id, created_at=datetime.now(UTC))
        store = self._read()
        store["feedback_events"].append(
            {
                **event.model_dump(mode="json"),
                "rating": request.rating,
                "signal": request.signal,
                "comment": request.comment,
            }
        )
        self._write(store)
        return event

    def has_session(self, session_id: UUID) -> bool:
        store = self._read()
        return any(item["id"] == str(session_id) for item in store["style_sessions"])


local_repository = LocalRepository()

