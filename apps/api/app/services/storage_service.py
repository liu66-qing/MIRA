from datetime import UTC, datetime, timedelta
import hashlib
from pathlib import Path
from uuid import UUID

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import HTTPException, UploadFile, status

from app.core.config import get_settings
from app.schemas.style import ImageAsset


class StorageService:
    allowed_content_types = {"image/jpeg", "image/png", "image/webp"}

    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def r2_enabled(self) -> bool:
        return self.settings.prefer_external_services and self.settings.has_r2_config()

    def _r2_client(self):
        if not self.settings.has_r2_config():
            raise RuntimeError("R2 is not fully configured.")
        return boto3.client(
            "s3",
            endpoint_url=self.settings.r2_endpoint_url,
            aws_access_key_id=self.settings.r2_access_key_id,
            aws_secret_access_key=self.settings.r2_secret_access_key,
            region_name="auto",
        )

    def _write_local(self, storage_key: str, content: bytes) -> None:
        safe_name = storage_key.replace("/", "_")
        local_path = self.settings.local_upload_dir / safe_name
        local_path.write_bytes(content)

    def _write_r2(self, storage_key: str, content: bytes, content_type: str) -> None:
        client = self._r2_client()
        client.put_object(
            Bucket=self.settings.r2_bucket,
            Key=storage_key,
            Body=content,
            ContentType=content_type,
            Metadata={"delete-after-hours": str(self.settings.upload_retention_hours)},
        )

    def health_check(self) -> None:
        client = self._r2_client()
        client.head_bucket(Bucket=self.settings.r2_bucket)

    async def store_face_image(self, upload: UploadFile) -> ImageAsset:
        if upload.content_type not in self.allowed_content_types:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail={
                    "error": {
                        "code": "UNSUPPORTED_MEDIA_TYPE",
                        "message": "Only JPEG, PNG, and WEBP images are supported.",
                    }
                },
            )

        content = await upload.read()
        if len(content) > self.settings.max_upload_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail={
                    "error": {
                        "code": "FILE_TOO_LARGE",
                        "message": "Image exceeds the 8MB MVP upload limit.",
                    }
                },
            )

        digest = hashlib.sha256(content).hexdigest()
        asset_id = UUID(digest[:32])
        suffix = Path(upload.filename or "upload.jpg").suffix.lower() or ".jpg"
        storage_key = f"face-inputs/{asset_id}{suffix}"

        if self.r2_enabled:
            try:
                self._write_r2(storage_key, content, upload.content_type or "application/octet-stream")
            except (BotoCoreError, ClientError) as exc:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail={
                        "error": {
                            "code": "UPSTREAM_ERROR",
                            "message": (
                                "R2 upload failed. Check bucket name, endpoint URL, "
                                f"and token permissions. {exc.__class__.__name__}"
                            ),
                        }
                    },
                ) from exc
        else:
            self._write_local(storage_key, content)

        now = datetime.now(UTC)
        return ImageAsset(
            id=asset_id,
            filename=upload.filename or f"{asset_id}{suffix}",
            storage_key=storage_key,
            content_type=upload.content_type,
            size_bytes=len(content),
            analyzed_at=now,
            delete_after=now + timedelta(hours=self.settings.upload_retention_hours),
        )

    def cleanup_expired_local_images(self) -> int:
        now = datetime.now(UTC)
        deleted = 0
        for path in self.settings.local_upload_dir.glob("*"):
            if path.is_file() and datetime.fromtimestamp(path.stat().st_mtime, UTC) < now - timedelta(hours=72):
                path.unlink(missing_ok=True)
                deleted += 1
        return deleted

    def delete_object(self, storage_key: str) -> None:
        if self.r2_enabled:
            client = self._r2_client()
            client.delete_object(Bucket=self.settings.r2_bucket, Key=storage_key)
            return
        local_path = self.settings.local_upload_dir / storage_key.replace("/", "_")
        local_path.unlink(missing_ok=True)


storage_service = StorageService()
