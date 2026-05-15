from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from pydantic import ValidationError

from app.schemas.style import ProfileRunResponse
from app.services.style_profile_service import style_profile_service
from app.services.storage_service import storage_service

router = APIRouter(prefix="/style-profile", tags=["style-profile"])


@router.post("", response_model=ProfileRunResponse, status_code=status.HTTP_201_CREATED)
async def create_style_profile(
    image: UploadFile = File(...),
    questionnaire: str = Form(...),
) -> ProfileRunResponse:
    try:
        parsed = style_profile_service.parse_questionnaire(questionnaire)
    except (ValueError, ValidationError) as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    try:
        return await style_profile_service.create_profile(image, parsed)
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/cleanup")
async def cleanup_expired_images() -> dict[str, int]:
    return {"deleted": storage_service.cleanup_expired_local_images()}
