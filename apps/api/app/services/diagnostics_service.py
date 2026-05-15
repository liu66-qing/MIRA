import httpx
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import get_settings
from app.repositories.supabase_repository import supabase_repository
from app.schemas.diagnostics import DiagnosticCheck, DiagnosticsResponse
from app.services.storage_service import storage_service


class DiagnosticsService:
    def __init__(self) -> None:
        self.settings = get_settings()

    async def check_openai(self) -> DiagnosticCheck:
        if not self.settings.has_openai_config():
            return DiagnosticCheck(status="skipped", message="OpenAI relay is not fully configured or MIRA_LLM_MODE is not openai.")

        endpoint = f"{self.settings.openai_base_url.rstrip('/')}/responses"
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(
                    endpoint,
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {self.settings.openai_api_key}",
                    },
                    json={
                        "model": self.settings.llm_model,
                        "input": [
                            {
                                "type": "message",
                                "role": "developer",
                                "content": [
                                    {
                                        "type": "input_text",
                                        "text": "You are checking API connectivity.",
                                    }
                                ],
                            },
                            {
                                "type": "message",
                                "role": "user",
                                "content": [
                                    {
                                        "type": "input_text",
                                        "text": "Return exactly: ok",
                                    }
                                ],
                            },
                        ],
                        "max_output_tokens": 8,
                    },
                )
            if response.status_code in {401, 403}:
                return DiagnosticCheck(status="error", message="OpenAI relay rejected the API key. Check the relay key, account status, and model access.")
            response.raise_for_status()
            text = response.text.lower()
            if "ok" not in text:
                return DiagnosticCheck(
                    status="warning",
                    message="OpenAI relay responded, but output was unexpected. The relay is reachable.",
                )
            return DiagnosticCheck(
                status="ok",
                message="OpenAI-compatible Responses endpoint is reachable.",
            )
        except httpx.HTTPStatusError as exc:
            return DiagnosticCheck(status="error", message=f"OpenAI relay check failed with HTTP {exc.response.status_code}.")
        except httpx.HTTPError as exc:
            return DiagnosticCheck(status="error", message=f"OpenAI relay check failed: {exc.__class__.__name__}")
        except Exception as exc:
            return DiagnosticCheck(status="error", message=f"OpenAI relay check failed: {exc.__class__.__name__}")

    async def check_supabase(self) -> DiagnosticCheck:
        if not self.settings.has_supabase_config():
            return DiagnosticCheck(status="skipped", message="Supabase URL or service key is missing.")

        try:
            await supabase_repository.health_check()
            return DiagnosticCheck(status="ok", message="Supabase REST API can read style_sessions.")
        except httpx.HTTPStatusError as exc:
            status_code = exc.response.status_code
            if status_code == 404:
                return DiagnosticCheck(status="error", message="Supabase table style_sessions was not found. Run the migration SQL first.")
            return DiagnosticCheck(status="error", message=f"Supabase REST check failed with HTTP {status_code}.")
        except httpx.HTTPError as exc:
            return DiagnosticCheck(status="error", message=f"Supabase REST check failed: {exc.__class__.__name__}")

    async def check_r2(self) -> DiagnosticCheck:
        if not self.settings.has_r2_config():
            return DiagnosticCheck(status="skipped", message="R2 endpoint, access key, secret, or bucket is missing.")

        try:
            storage_service.health_check()
            return DiagnosticCheck(status="ok", message="R2 bucket is reachable.")
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "ClientError")
            return DiagnosticCheck(status="error", message=f"R2 check failed: {code}. Check bucket name and token permissions.")
        except BotoCoreError as exc:
            return DiagnosticCheck(status="error", message=f"R2 check failed: {exc.__class__.__name__}.")
        except Exception as exc:
            return DiagnosticCheck(status="error", message=f"R2 check failed: {exc.__class__.__name__}.")

    async def run(self) -> DiagnosticsResponse:
        return DiagnosticsResponse(
            openai=await self.check_openai(),
            supabase=await self.check_supabase(),
            r2=await self.check_r2(),
        )


diagnostics_service = DiagnosticsService()
