"""Image analysis service: extracts styling signals from user photos.

Supports two modes:
  - "openai": uses OpenAI Vision API (gpt-4o) for real image understanding
  - "mock" (default): returns heuristic-based signals without network calls

The service extracts NON-MEDICAL styling signals only:
  - Contrast level, undertone hints, face shape hints
  - Feature balance notes for makeup direction
  - Never outputs identity, attractiveness, or medical assessments
"""

import base64
from pathlib import Path

import httpx

from app.core.config import get_settings
from app.schemas.style import ImageAsset, ImageSignals, Questionnaire


VISION_SYSTEM_PROMPT = """You are MIRA's image analysis module. Your job is to extract NON-MEDICAL styling signals from a user's photo to guide makeup and outfit recommendations.

RULES:
1. NEVER comment on attractiveness, identity, age appearance, or make medical assessments
2. NEVER use phrases like "you look like", "your face is", or any identity-related language
3. Only output objective styling signals: contrast level, undertone direction, face shape category, feature balance
4. Keep all outputs as neutral technical descriptors, not judgments
5. If the image is unclear or not a face photo, return safe defaults

Output a JSON object with exactly these fields:
- face_shape_hint: one of "oval", "round", "square", "heart", "oblong", "diamond" + optional modifier like "soft angle" (max 80 chars)
- contrast_level: "low", "medium", or "high" (based on hair-skin-eye contrast)
- undertone_hint: "warm", "cool", "neutral", or "unknown"
- feature_balance_notes: array of 2-4 styling-only notes about how to approach makeup (e.g., "brow structure supports defined arches", "eye spacing suggests centered highlight placement")
- safety_notice: always include "Image analysis is limited to non-medical styling signals."
"""

VISION_USER_PROMPT_TEMPLATE = """Analyze this photo for styling signals only. The user's preferences:
- Scenario: {scenario}
- Style goal: {style_goal}
- Skin type (self-reported): {skin_type}
- Color preference: {color_preference}

Extract: face_shape_hint, contrast_level, undertone_hint, feature_balance_notes, safety_notice.
Return ONLY valid JSON matching the schema."""


class ImageAnalysisService:
    """Extracts styling signals from user photos via Vision API or heuristics."""

    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def is_vision_available(self) -> bool:
        """True when OpenAI Vision API is configured."""
        return self.settings.has_openai_config()

    async def analyze(self, image: ImageAsset, questionnaire: Questionnaire) -> ImageSignals:
        """Analyze image and return styling signals.

        Tries Vision API first if configured, falls back to heuristic analysis.
        """
        if self.is_vision_available:
            try:
                return await self._analyze_with_vision(image, questionnaire)
            except Exception:
                pass

        return self._analyze_heuristic(questionnaire)

    async def analyze_from_path(self, image_path: str, questionnaire: Questionnaire) -> ImageSignals:
        """Analyze a local image file. Used when image hasn't been uploaded to storage yet."""
        if self.is_vision_available:
            try:
                return await self._analyze_local_with_vision(image_path, questionnaire)
            except Exception:
                pass

        return self._analyze_heuristic(questionnaire)

    # ── Vision API implementation ──────────────────────────────────────────────

    async def _analyze_with_vision(self, image: ImageAsset, questionnaire: Questionnaire) -> ImageSignals:
        """Call OpenAI Vision API with the stored image URL."""
        # Build image URL from storage key
        image_url = self._get_image_url(image.storage_key)
        if not image_url:
            return self._analyze_heuristic(questionnaire)

        return await self._call_vision_api(image_url, questionnaire)

    async def _analyze_local_with_vision(self, image_path: str, questionnaire: Questionnaire) -> ImageSignals:
        """Call OpenAI Vision API with a base64-encoded local image."""
        path = Path(image_path)
        if not path.exists():
            return self._analyze_heuristic(questionnaire)

        image_bytes = path.read_bytes()
        # Determine MIME type
        suffix = path.suffix.lower()
        mime_map = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
        mime_type = mime_map.get(suffix, "image/jpeg")

        b64_data = base64.b64encode(image_bytes).decode("utf-8")
        data_url = f"data:{mime_type};base64,{b64_data}"

        return await self._call_vision_api(data_url, questionnaire)

    async def _call_vision_api(self, image_url: str, questionnaire: Questionnaire) -> ImageSignals:
        """Make the actual Vision API call and parse the response."""
        import json

        user_prompt = VISION_USER_PROMPT_TEMPLATE.format(
            scenario=questionnaire.scenario.value,
            style_goal=questionnaire.style_goal,
            skin_type=questionnaire.skin_type.value,
            color_preference=questionnaire.color_preference,
        )

        # Try SDK first
        try:
            return await self._vision_sdk(image_url, user_prompt)
        except Exception:
            pass

        # Fallback to HTTP
        return await self._vision_http(image_url, user_prompt)

    async def _vision_sdk(self, image_url: str, user_prompt: str) -> ImageSignals:
        """Use OpenAI SDK for vision analysis."""
        import json
        from openai import AsyncOpenAI

        client = AsyncOpenAI(
            api_key=self.settings.openai_api_key,
            base_url=self.settings.openai_base_url,
        )

        # Use chat completions with vision
        response = await client.chat.completions.create(
            model=self.settings.llm_model,
            messages=[
                {"role": "system", "content": VISION_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": user_prompt},
                        {"type": "image_url", "image_url": {"url": image_url, "detail": "low"}},
                    ],
                },
            ],
            response_format={"type": "json_object"},
            max_tokens=500,
            temperature=0.3,
        )

        content = response.choices[0].message.content
        data = json.loads(content)
        return self._parse_vision_response(data)

    async def _vision_http(self, image_url: str, user_prompt: str) -> ImageSignals:
        """Use raw HTTP for vision analysis (fallback when SDK fails)."""
        import json

        endpoint = f"{self.settings.openai_base_url.rstrip('/')}/chat/completions"
        payload = {
            "model": self.settings.llm_model,
            "messages": [
                {"role": "system", "content": VISION_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": user_prompt},
                        {"type": "image_url", "image_url": {"url": image_url, "detail": "low"}},
                    ],
                },
            ],
            "response_format": {"type": "json_object"},
            "max_tokens": 500,
            "temperature": 0.3,
        }
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.settings.openai_api_key}",
        }

        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(endpoint, headers=headers, json=payload)
        resp.raise_for_status()

        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        return self._parse_vision_response(parsed)

    def _parse_vision_response(self, data: dict) -> ImageSignals:
        """Parse and validate Vision API response into ImageSignals."""
        # Validate contrast_level
        contrast = data.get("contrast_level", "medium")
        if contrast not in ("low", "medium", "high"):
            contrast = "medium"

        # Validate undertone_hint
        undertone = data.get("undertone_hint", "unknown")
        if undertone not in ("warm", "cool", "neutral", "unknown"):
            undertone = "unknown"

        # Validate face_shape_hint
        face_shape = data.get("face_shape_hint", "balanced oval/soft angle hint")
        if len(face_shape) > 80:
            face_shape = face_shape[:77] + "..."

        # Validate feature_balance_notes
        notes = data.get("feature_balance_notes", [])
        if not isinstance(notes, list) or len(notes) < 1:
            notes = ["Use this as a style signal only, not identity or attractiveness scoring."]
        notes = notes[:5]

        # Always enforce safety notice
        safety = "Image analysis is limited to non-medical styling signals. Uploaded images are marked for deletion after 72 hours."

        return ImageSignals(
            face_shape_hint=face_shape,
            contrast_level=contrast,
            undertone_hint=undertone,
            feature_balance_notes=notes,
            safety_notice=safety,
        )

    # ── Heuristic fallback ─────────────────────────────────────────────────────

    def _analyze_heuristic(self, questionnaire: Questionnaire) -> ImageSignals:
        """Deterministic fallback when Vision API is unavailable."""
        contrast = "medium"
        if questionnaire.color_preference in {"clear", "bright", "high_contrast"}:
            contrast = "high"
        elif questionnaire.color_preference in {"muted", "soft", "low_saturation"}:
            contrast = "low"

        # Scenario-aware notes
        scenario_notes = {
            "daily_work": [
                "Keep base makeup lightweight for a professional, approachable look.",
                "Focus on even skin tone rather than heavy coverage.",
                "Brow definition adds structure without being dramatic.",
            ],
            "interview": [
                "Prioritize clean, defined features for professional confidence.",
                "Moderate contrast in eye makeup supports a polished appearance.",
                "Avoid overly trendy elements that may distract.",
            ],
            "date": [
                "Soft focus on skin with light-catching highlights.",
                "Warm tones around eyes and cheeks create approachability.",
                "Lip color can be the focal point for a date look.",
            ],
            "travel": [
                "Minimal layers for durability and comfort.",
                "SPF-integrated products reduce steps.",
                "Focus on skin health over coverage.",
            ],
            "formal": [
                "Structured makeup with defined contours suits formal settings.",
                "Matte finishes photograph well under event lighting.",
                "Coordinate lip and cheek tones for cohesion.",
            ],
        }

        notes = scenario_notes.get(
            questionnaire.scenario.value,
            [
                "Use this as a style signal only, not identity or attractiveness scoring.",
                "Keep base makeup lightweight so facial structure remains readable.",
                "Add definition around brows and lashes before increasing color intensity.",
            ],
        )

        return ImageSignals(
            face_shape_hint="balanced oval/soft angle hint",
            contrast_level=contrast,
            undertone_hint="unknown",
            feature_balance_notes=notes,
            safety_notice="Image analysis is limited to non-medical styling signals. Uploaded images are marked for deletion after 72 hours.",
        )

    # ── Helpers ────────────────────────────────────────────────────────────────

    def _get_image_url(self, storage_key: str) -> str | None:
        """Build accessible URL for stored image. Returns None if not accessible."""
        if self.settings.has_r2_config():
            # R2 presigned URL would go here; for now use local path
            local_path = self.settings.local_upload_dir / storage_key
            if local_path.exists():
                # Convert to base64 data URL for API call
                image_bytes = local_path.read_bytes()
                suffix = local_path.suffix.lower()
                mime_map = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
                mime_type = mime_map.get(suffix, "image/jpeg")
                b64_data = base64.b64encode(image_bytes).decode("utf-8")
                return f"data:{mime_type};base64,{b64_data}"
        else:
            # Local storage fallback
            local_path = self.settings.local_upload_dir / storage_key
            if local_path.exists():
                image_bytes = local_path.read_bytes()
                suffix = local_path.suffix.lower()
                mime_map = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
                mime_type = mime_map.get(suffix, "image/jpeg")
                b64_data = base64.b64encode(image_bytes).decode("utf-8")
                return f"data:{mime_type};base64,{b64_data}"

        return None


image_analysis_service = ImageAnalysisService()
