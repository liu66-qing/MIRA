from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "MIRA API"
    api_v1_prefix: str = "/api/v1"
    cors_origins: str = Field(default="http://localhost:3000", alias="MIRA_API_CORS_ORIGINS")

    llm_mode: str = Field(default="mock", alias="MIRA_LLM_MODE")
    openai_api_key: str | None = Field(default=None, alias="MIRA_OPENAI_API_KEY")
    openai_base_url: str | None = Field(default=None, alias="MIRA_OPENAI_BASE_URL")
    llm_model: str = Field(default="gpt-5.5", alias="MIRA_LLM_MODEL")
    embedding_model: str = Field(default="text-embedding-3-small", alias="MIRA_EMBEDDING_MODEL")

    supabase_url: str | None = Field(default=None, alias="MIRA_SUPABASE_URL")
    supabase_service_key: str | None = Field(default=None, alias="MIRA_SUPABASE_SERVICE_KEY")

    r2_endpoint_url: str | None = Field(default=None, alias="MIRA_R2_ENDPOINT_URL")
    r2_access_key_id: str | None = Field(default=None, alias="MIRA_R2_ACCESS_KEY_ID")
    r2_secret_access_key: str | None = Field(default=None, alias="MIRA_R2_SECRET_ACCESS_KEY")
    r2_bucket: str = Field(default="mira-private-images", alias="MIRA_R2_BUCKET")

    prefer_external_services: bool = Field(default=True, alias="MIRA_PREFER_EXTERNAL_SERVICES")
    upload_retention_hours: int = 72
    max_upload_bytes: int = 8 * 1024 * 1024
    data_dir: Path = Path(__file__).resolve().parents[1] / "data"
    local_upload_dir: Path = Path(__file__).resolve().parents[2] / ".local_uploads"

    model_config = SettingsConfigDict(
        env_file=(".env", ".env.local"),
        env_file_encoding="utf-8",
        populate_by_name=True,
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    def has_openai_config(self) -> bool:
        return bool(self.openai_api_key and self.openai_base_url and self.llm_mode == "openai")

    def has_supabase_config(self) -> bool:
        return bool(self.supabase_url and self.supabase_service_key)

    def has_r2_config(self) -> bool:
        return bool(
            self.r2_endpoint_url
            and self.r2_access_key_id
            and self.r2_secret_access_key
            and self.r2_bucket
        )


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.local_upload_dir.mkdir(parents=True, exist_ok=True)
    return settings
