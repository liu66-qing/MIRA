"""POST /api/feedback and GET /api/profile/{user_id} for MIMA MVP."""

from fastapi import APIRouter, HTTPException, Query, status

from app.schemas.mirror import (
    MirrorFeedbackRequest,
    MirrorFeedbackResponse,
    ProfileResponse,
)
from app.services.task_service import task_service

router = APIRouter(tags=["mirror"])


@router.post("/feedback", response_model=MirrorFeedbackResponse, status_code=status.HTTP_201_CREATED)
async def submit_feedback(payload: MirrorFeedbackRequest) -> MirrorFeedbackResponse:
    try:
        return task_service.submit_feedback(payload)
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": {
                    "code": "NOT_FOUND",
                    "message": f"Task {exc.args[0]} not found.",
                }
            },
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": str(exc),
                }
            },
        ) from exc


@router.get("/profile/{user_id}", response_model=ProfileResponse)
async def get_profile(
    user_id: str,
    include_history: bool = Query(default=True),
    limit: int = Query(default=10, ge=1, le=50),
) -> ProfileResponse:
    profile = task_service.get_profile(user_id)
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": {
                    "code": "NOT_FOUND",
                    "message": f"No profile found for user {user_id}.",
                }
            },
        )
    if not include_history:
        profile.history = []
    else:
        profile.history = profile.history[-limit:]
    return profile
