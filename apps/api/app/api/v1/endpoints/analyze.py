"""POST /api/analyze – start a MIMA mirror analysis task.

Accepts multipart/form-data (image upload) or JSON body.
"""

import json
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, UploadFile, status
from pydantic import ValidationError
from starlette.datastructures import UploadFile as StarletteUploadFile

from app.schemas.mirror import (
    AnalyzeOptions,
    AnalyzeRequest,
    AnalyzeResponse,
    AnalyzeUserPreferences,
    ErrorDetail,
)
from app.services.storage_service import storage_service
from app.services.task_service import task_service

router = APIRouter(prefix="/analyze", tags=["analyze"])


async def _parse_preferences(raw: str) -> AnalyzeUserPreferences:
    try:
        data = json.loads(raw)
        return AnalyzeUserPreferences.model_validate(data)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": str(exc),
                    "details": {"field": "user_preferences"},
                }
            },
        ) from exc


async def _parse_options(raw: str | None) -> AnalyzeOptions:
    if not raw:
        return AnalyzeOptions()
    try:
        data = json.loads(raw)
        return AnalyzeOptions.model_validate(data)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": str(exc),
                    "details": {"field": "options"},
                }
            },
        ) from exc


@router.post("", response_model=AnalyzeResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_analysis(request: Request) -> AnalyzeResponse:
    """Start a MIMA mirror analysis task from multipart or JSON input."""
    content_type = request.headers.get("content-type", "").lower()

    if content_type.startswith("application/json"):
        return await _create_analysis_from_json_payload(await request.json())

    form = await request.form()
    raw_preferences = form.get("user_preferences")
    if not isinstance(raw_preferences, str):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "user_preferences is required for multipart upload.",
                    "details": {"field": "user_preferences"},
                }
            },
        )

    prefs = await _parse_preferences(raw_preferences)
    opts = await _parse_options(form.get("options") if isinstance(form.get("options"), str) else None)
    user_id = form.get("user_id") if isinstance(form.get("user_id"), str) else None
    image = form.get("image")
    image_url = form.get("image_url") if isinstance(form.get("image_url"), str) else None
    image_base64 = form.get("image_base64") if isinstance(form.get("image_base64"), str) else None

    if isinstance(image, (UploadFile, StarletteUploadFile)) and image.filename:
        image_asset = await storage_service.store_face_image(image)
        image_id = str(image_asset.id)
        image_ref = {
            "kind": "uploaded_file",
            "image_id": image_id,
            "storage_key": image_asset.storage_key,
            "content_type": image_asset.content_type,
        }
    elif image_url or image_base64:
        image_id = f"img_{uuid4().hex[:12]}"
        image_ref = {
            "kind": "signed_url" if image_url else "base64",
            "image_id": image_id,
        }
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Provide image, image_url, or image_base64.",
                    "details": {"field": "image"},
                }
            },
        )

    request = AnalyzeRequest(
        user_id=user_id,
        image_url=image_url,
        image_base64=image_base64,
        user_preferences=prefs,
        options=opts,
    )

    try:
        return await task_service.create_analyze_task(
            request=request,
            image_id=image_id,
            image_ref=image_ref,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": f"Analysis pipeline failed: {exc}",
                }
            },
        ) from exc


@router.post("/json", response_model=AnalyzeResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_analysis_json(request: AnalyzeRequest) -> AnalyzeResponse:
    """Start a MIMA mirror analysis task from a JSON body with image_url or image_base64."""
    return await _create_analysis_from_json_request(request)


async def _create_analysis_from_json_payload(payload: dict) -> AnalyzeResponse:
    try:
        request = AnalyzeRequest.model_validate(payload)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": str(exc),
                    "details": {"field": "body"},
                }
            },
        ) from exc
    return await _create_analysis_from_json_request(request)


async def _create_analysis_from_json_request(request: AnalyzeRequest) -> AnalyzeResponse:
    if not (request.image_url or request.image_base64):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "JSON analyze requests require image_url or image_base64.",
                    "details": {"field": "image_url"},
                }
            },
        )

    image_id = f"img_{uuid4().hex[:12]}"
    image_ref = {
        "kind": "signed_url" if request.image_url else "base64",
        "image_id": image_id,
    }

    try:
        return await task_service.create_analyze_task(
            request=request,
            image_id=image_id,
            image_ref=image_ref,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": f"Analysis pipeline failed: {exc}",
                }
            },
        ) from exc
