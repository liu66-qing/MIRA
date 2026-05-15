from fastapi import APIRouter

from app.schemas.diagnostics import DiagnosticsResponse
from app.services.diagnostics_service import diagnostics_service

router = APIRouter(prefix="/diagnostics", tags=["diagnostics"])


@router.get("", response_model=DiagnosticsResponse)
async def diagnostics() -> DiagnosticsResponse:
    return await diagnostics_service.run()

