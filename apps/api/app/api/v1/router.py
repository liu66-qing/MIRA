from fastapi import APIRouter

from app.api.v1.endpoints import diagnostics, feedback, profiles

api_router = APIRouter()
api_router.include_router(diagnostics.router)
api_router.include_router(profiles.router)
api_router.include_router(feedback.router)
