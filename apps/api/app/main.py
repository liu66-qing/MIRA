from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder

from app.api.v1.endpoints import analyze, mirror_feedback, results, traces
from app.api.v1.router import api_router
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(title=settings.app_name, version="0.1.0")


def _error_code_for_status(status_code: int) -> str:
    return {
        400: "BAD_REQUEST",
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        409: "TASK_STATE_CONFLICT",
        413: "FILE_TOO_LARGE",
        415: "UNSUPPORTED_MEDIA_TYPE",
        422: "VALIDATION_ERROR",
        429: "RATE_LIMITED",
        500: "INTERNAL_ERROR",
        502: "UPSTREAM_ERROR",
        503: "SERVICE_UNAVAILABLE",
    }.get(status_code, "INTERNAL_ERROR")


@app.exception_handler(HTTPException)
async def mira_http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    if isinstance(exc.detail, dict) and "error" in exc.detail:
        return JSONResponse(status_code=exc.status_code, content=exc.detail, headers=exc.headers)

    if isinstance(exc.detail, str):
        message = exc.detail
    else:
        return await http_exception_handler(request, exc)

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": _error_code_for_status(exc.status_code),
                "message": message,
            }
        },
        headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def mira_validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    first_error = exc.errors()[0] if exc.errors() else {}
    field = ".".join(str(part) for part in first_error.get("loc", []) if part != "body")
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": first_error.get("msg", "Request validation failed."),
                "details": {
                    "field": field or None,
                    "errors": jsonable_encoder(exc.errors()),
                },
            }
        },
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# V1 compatibility routes (existing style-profile, feedback, diagnostics)
app.include_router(api_router, prefix=settings.api_v1_prefix)

# MIMA MVP routes at /api/analyze, /api/result, /api/trace, /api/feedback, /api/profile
app.include_router(analyze.router, prefix="/api")
app.include_router(results.router, prefix="/api")
app.include_router(traces.router, prefix="/api")
app.include_router(mirror_feedback.router, prefix="/api")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "mira-api"}
