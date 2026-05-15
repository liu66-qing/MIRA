from fastapi import APIRouter, HTTPException, status

from app.repositories.profile_repository import profile_repository
from app.schemas.style import FeedbackRequest, FeedbackResponse

router = APIRouter(prefix="/feedback", tags=["feedback"])


@router.post("", response_model=FeedbackResponse, status_code=status.HTTP_201_CREATED)
async def submit_feedback(payload: FeedbackRequest) -> FeedbackResponse:
    if not await profile_repository.has_session(payload.session_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Style session not found.")
    try:
        return await profile_repository.add_feedback(payload)
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
