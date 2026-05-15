"""GET /api/result/{task_id} – return analysis result or progress."""

from fastapi import APIRouter, HTTPException, status

from app.schemas.mirror import ResultResponse
from app.services.task_service import task_service

router = APIRouter(prefix="/result", tags=["result"])


@router.get("/{task_id}", response_model=ResultResponse)
async def get_result(task_id: str) -> ResultResponse:
    result = task_service.get_result(task_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": {
                    "code": "NOT_FOUND",
                    "message": f"Task {task_id} not found.",
                }
            },
        )
    return result
