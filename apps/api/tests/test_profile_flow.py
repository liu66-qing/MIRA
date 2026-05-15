import json
import os
import sys
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ["MIRA_LLM_MODE"] = "mock"
os.environ["MIRA_PREFER_EXTERNAL_SERVICES"] = "false"

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.main import app


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_create_profile_and_feedback(client: TestClient) -> None:
    questionnaire = {
        "age_range": "25-30",
        "skin_type": "combination",
        "budget_min": 50,
        "budget_max": 180,
        "scenario": "daily_work",
        "style_goal": "希望通勤看起来更清爽可信",
        "avoid": ["过度闪片"],
        "makeup_experience": "beginner",
        "hair_preference": "low_maintenance",
        "color_preference": "muted",
    }

    response = client.post(
        "/api/v1/style-profile",
        files={"image": ("face.png", BytesIO(b"fake-png"), "image/png")},
        data={"questionnaire": json.dumps(questionnaire, ensure_ascii=False)},
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["profile"]["reference_paths"]
    assert payload["profile"]["product_map"]
    assert len(payload["trace"]) == 5
    assert payload["image_asset"]["delete_after"]

    feedback = client.post(
        "/api/v1/feedback",
        json={
            "session_id": payload["session_id"],
            "rating": 5,
            "signal": "useful",
            "comment": "路径清楚",
        },
    )
    assert feedback.status_code == 201
    assert feedback.json()["session_id"] == payload["session_id"]
