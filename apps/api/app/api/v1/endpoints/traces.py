"""GET /api/trace/{task_id} – return sanitized agent execution trace."""

from fastapi import APIRouter, HTTPException, status

from app.schemas.mirror import TraceResponse
from app.services.task_service import task_service

router = APIRouter(prefix="/trace", tags=["trace"])


@router.get("/{task_id}", response_model=TraceResponse)
async def get_trace(task_id: str) -> TraceResponse:
    trace = task_service.get_trace(task_id)
    if trace is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": {
                    "code": "NOT_FOUND",
                    "message": f"Task {task_id} not found.",
                }
            },
        )
    return trace
