from datetime import UTC, datetime
from uuid import UUID, uuid4

import httpx

from app.core.config import get_settings
from app.schemas.style import FeedbackRequest, FeedbackResponse, ProfileRunResponse, Questionnaire


class SupabaseRepository:
    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def enabled(self) -> bool:
        return self.settings.prefer_external_services and self.settings.has_supabase_config()

    def _headers(self, prefer_representation: bool = False) -> dict[str, str]:
        if not self.settings.supabase_service_key:
            raise RuntimeError("Supabase service key is not configured.")
        headers = {
            "apikey": self.settings.supabase_service_key,
            "Authorization": f"Bearer {self.settings.supabase_service_key}",
            "Content-Type": "application/json",
        }
        if prefer_representation:
            headers["Prefer"] = "return=representation"
        return headers

    def _rest_url(self, table: str) -> str:
        if not self.settings.supabase_url:
            raise RuntimeError("Supabase URL is not configured.")
        return f"{self.settings.supabase_url.rstrip('/')}/rest/v1/{table}"

    async def health_check(self) -> None:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(
                self._rest_url("style_sessions"),
                headers=self._headers(),
                params={"select": "id", "limit": "1"},
            )
        response.raise_for_status()

    async def save_profile_run(self, run: ProfileRunResponse, questionnaire: Questionnaire) -> None:
        if not self.enabled:
            return

        session_payload = {
            "id": str(run.session_id),
            "questionnaire": questionnaire.model_dump(mode="json"),
            "image_storage_key": run.image_asset.storage_key,
            "image_delete_after": run.image_asset.delete_after.isoformat(),
            "image_signals": run.image_signals.model_dump(mode="json"),
        }
        profile_payload = {
            "session_id": str(run.session_id),
            "profile": run.profile.model_dump(mode="json"),
            "agent_trace": [item.model_dump(mode="json") for item in run.trace],
        }

        async with httpx.AsyncClient(timeout=15) as client:
            session_response = await client.post(
                self._rest_url("style_sessions"),
                headers=self._headers(prefer_representation=True),
                json=session_payload,
            )
            session_response.raise_for_status()

            profile_response = await client.post(
                self._rest_url("style_profiles"),
                headers=self._headers(prefer_representation=True),
                json=profile_payload,
            )
            profile_response.raise_for_status()

    async def add_feedback(self, request: FeedbackRequest) -> FeedbackResponse:
        if not self.enabled:
            raise RuntimeError("Supabase repository is not enabled.")

        event_id = uuid4()
        payload = {
            "id": str(event_id),
            "session_id": str(request.session_id),
            "rating": request.rating,
            "signal": request.signal,
            "comment": request.comment,
        }
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(
                self._rest_url("feedback_events"),
                headers=self._headers(prefer_representation=True),
                json=payload,
            )
        response.raise_for_status()
        created = response.json()[0] if response.json() else {}
        return FeedbackResponse(
            id=UUID(created.get("id", str(event_id))),
            session_id=request.session_id,
            created_at=datetime.fromisoformat(created["created_at"].replace("Z", "+00:00"))
            if created.get("created_at")
            else datetime.now(UTC),
        )

    async def has_session(self, session_id: UUID) -> bool:
        if not self.enabled:
            return False

        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(
                self._rest_url("style_sessions"),
                headers=self._headers(),
                params={"id": f"eq.{session_id}", "select": "id", "limit": "1"},
            )
        response.raise_for_status()
        return bool(response.json())


supabase_repository = SupabaseRepository()
