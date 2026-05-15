from uuid import UUID

import httpx

from app.repositories.local_repository import local_repository
from app.repositories.supabase_repository import supabase_repository
from app.schemas.style import FeedbackRequest, FeedbackResponse, ProfileRunResponse, Questionnaire


class ProfileRepository:
    async def save_profile_run(self, run: ProfileRunResponse, questionnaire: Questionnaire) -> None:
        local_repository.save_profile_run(run)
        if not supabase_repository.enabled:
            return
        try:
            await supabase_repository.save_profile_run(run, questionnaire)
        except httpx.HTTPStatusError as exc:
            raise RuntimeError(f"Supabase profile write failed: {exc.response.status_code} {exc.response.text}") from exc
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Supabase profile write failed: {exc}") from exc

    async def add_feedback(self, request: FeedbackRequest) -> FeedbackResponse:
        if supabase_repository.enabled:
            try:
                return await supabase_repository.add_feedback(request)
            except httpx.HTTPStatusError as exc:
                raise RuntimeError(f"Supabase feedback write failed: {exc.response.status_code} {exc.response.text}") from exc
            except httpx.HTTPError as exc:
                raise RuntimeError(f"Supabase feedback write failed: {exc}") from exc
        return local_repository.add_feedback(request)

    async def has_session(self, session_id: UUID) -> bool:
        if local_repository.has_session(session_id):
            return True
        if not supabase_repository.enabled:
            return False
        try:
            return await supabase_repository.has_session(session_id)
        except httpx.HTTPError:
            return False


profile_repository = ProfileRepository()

