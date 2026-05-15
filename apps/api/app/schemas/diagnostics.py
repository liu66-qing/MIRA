from typing import Literal

from pydantic import BaseModel


class DiagnosticCheck(BaseModel):
    status: Literal["ok", "warning", "error", "skipped"]
    message: str


class DiagnosticsResponse(BaseModel):
    openai: DiagnosticCheck
    supabase: DiagnosticCheck
    r2: DiagnosticCheck

