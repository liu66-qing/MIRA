"""Test the full task flow: analyze -> result -> trace."""

import json
import os
import sys
import time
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


def test_analyze_returns_task_id(client: TestClient) -> None:
    """POST /api/analyze returns a task_id and exposes the polling contract."""
    prefs = {
        "age_range": "25-30",
        "scenario": "daily_work",
        "skin_type": "combination",
        "budget_min": 50,
        "budget_max": 200,
        "style_goal": "日常通勤清爽自然",
        "avoid": ["too_sweet"],
    }

    response = client.post(
        "/api/analyze",
        files={"image": ("face.png", BytesIO(b"fake-png"), "image/png")},
        data={"user_preferences": json.dumps(prefs, ensure_ascii=False)},
    )

    assert response.status_code == 202
    payload = response.json()
    assert "task_id" in payload
    assert payload["status"] in {"queued", "running", "completed"}
    assert payload["links"]["result"]
    assert payload["links"]["trace"]

    result_payload = None
    for _ in range(20):
        result_response = client.get(payload["links"]["result"])
        assert result_response.status_code == 200
        result_payload = result_response.json()
        if result_payload["status"] in {"completed", "partial"}:
            break
        time.sleep(0.05)

    assert result_payload is not None
    assert result_payload["status"] in {"completed", "partial"}
    assert result_payload["result"] is not None


def test_analyze_result_has_full_structure(client: TestClient) -> None:
    """GET /api/result/{task_id} returns complete result structure."""
    prefs = {
        "age_range": "25-30",
        "scenario": "daily_work",
        "skin_type": "sensitive",
        "budget_min": 50,
        "budget_max": 300,
        "style_goal": "清爽通勤",
        "avoid": ["too_sweet", "too_expensive"],
    }

    analyze_resp = client.post(
        "/api/analyze",
        files={"image": ("face.png", BytesIO(b"fake-png"), "image/png")},
        data={"user_preferences": json.dumps(prefs, ensure_ascii=False)},
    )
    task_id = analyze_resp.json()["task_id"]

    result_resp = client.get(f"/api/result/{task_id}")
    assert result_resp.status_code == 200
    payload = result_resp.json()
    assert payload["task_id"] == task_id
    assert payload["status"] == "completed"
    assert payload["result"] is not None
    result = payload["result"]
    assert "creator_matches" in result
    assert "style_verdict" in result
    assert "product_recommendations" in result
    assert "safety_warnings" in result
    assert "memory_summary" in result


def test_analyze_accepts_json_on_primary_route(client: TestClient) -> None:
    """POST /api/analyze accepts JSON with image_url on the documented route."""
    response = client.post(
        "/api/analyze",
        json={
            "user_id": "user_json_route",
            "image_url": "https://example.com/private-image.webp",
            "user_preferences": {
                "age_range": "unknown",
                "scenario": "daily_work",
                "skin_type": "unknown",
                "budget_min": 50,
                "budget_max": 300,
                "style_goal": "json route contract test",
            },
            "options": {"include_agent_trace": True},
        },
    )

    assert response.status_code == 202
    payload = response.json()
    assert payload["task_id"].startswith("task_")
    assert payload["links"]["result"].startswith("/api/result/")


def test_analyze_trace_has_minimum_steps(client: TestClient) -> None:
    """GET /api/trace/{task_id} returns at least 5 steps."""
    prefs = {
        "age_range": "25-30",
        "scenario": "daily_work",
        "skin_type": "normal",
        "budget_min": 100,
        "budget_max": 500,
        "style_goal": "测试风格目标",
    }

    analyze_resp = client.post(
        "/api/analyze",
        files={"image": ("face.png", BytesIO(b"fake-png"), "image/png")},
        data={"user_preferences": json.dumps(prefs, ensure_ascii=False)},
    )
    task_id = analyze_resp.json()["task_id"]

    trace_resp = client.get(f"/api/trace/{task_id}")
    assert trace_resp.status_code == 200
    payload = trace_resp.json()
    assert payload["task_id"] == task_id
    assert len(payload["steps"]) >= 5
    assert payload["orchestrator_plan"] is not None
    assert isinstance(payload["memory_updates"], list)


def test_analyze_result_not_found(client: TestClient) -> None:
    """GET /api/result/{nonexistent} returns 404."""
    resp = client.get("/api/result/task_nonexistent")
    assert resp.status_code == 404
    error = resp.json()["error"]
    assert error["code"] == "NOT_FOUND"


def test_analyze_trace_not_found(client: TestClient) -> None:
    """GET /api/trace/{nonexistent} returns 404."""
    resp = client.get("/api/trace/task_nonexistent")
    assert resp.status_code == 404
    error = resp.json()["error"]
    assert error["code"] == "NOT_FOUND"


def test_feedback_unknown_task_returns_404(client: TestClient) -> None:
    response = client.post(
        "/api/feedback",
        json={
            "task_id": "task_missing",
            "target_type": "overall",
            "event_type": "like",
        },
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_feedback_requires_target_id_for_non_overall(client: TestClient) -> None:
    response = client.post(
        "/api/feedback",
        json={
            "task_id": "task_missing",
            "target_type": "creator",
            "event_type": "like",
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_profile_created_for_user_after_analyze(client: TestClient) -> None:
    prefs = {
        "age_range": "25-30",
        "scenario": "daily_work",
        "skin_type": "normal",
        "budget_min": 100,
        "budget_max": 300,
        "style_goal": "保存 profile",
    }
    user_id = "user_profile_test"
    response = client.post(
        "/api/analyze",
        files={"image": ("face.png", BytesIO(b"profile-image"), "image/png")},
        data={"user_id": user_id, "user_preferences": json.dumps(prefs, ensure_ascii=False)},
    )
    assert response.status_code == 202

    profile = client.get(f"/api/profile/{user_id}").json()
    assert profile["user_id"] == user_id
    assert profile["current_profile"] is not None
    assert profile["memory"]["budget_limit_cny"] == 300


def test_creator_matches_have_score_breakdown(client: TestClient) -> None:
    """Creator matches include face/style/tag/feedback score breakdown."""
    prefs = {
        "age_range": "18-24",
        "scenario": "date",
        "skin_type": "normal",
        "budget_min": 0,
        "budget_max": 500,
        "style_goal": "柔和的约会风格",
        "creator_platforms": ["xiaohongshu", "douyin"],
    }

    analyze_resp = client.post(
        "/api/analyze",
        files={"image": ("face.png", BytesIO(b"fake-png"), "image/png")},
        data={"user_preferences": json.dumps(prefs, ensure_ascii=False)},
    )
    task_id = analyze_resp.json()["task_id"]

    result_resp = client.get(f"/api/result/{task_id}")
    matches = result_resp.json()["result"]["creator_matches"]
    for m in matches:
        assert "face_similarity" in m
        assert "style_similarity" in m
        assert "content_tag_similarity" in m
        assert "feedback_score" in m
        assert "final_score" in m
        # All scores must be between 0 and 1
        assert 0 <= m["face_similarity"] <= 1
        assert 0 <= m["style_similarity"] <= 1
        assert 0 <= m["content_tag_similarity"] <= 1
        assert 0 <= m["feedback_score"] <= 1
        assert 0 <= m["final_score"] <= 1


def test_product_recommendations_are_budget_filtered(client: TestClient) -> None:
    """Product recommendations respect budget_max constraint."""
    prefs = {
        "age_range": "25-30",
        "scenario": "daily_work",
        "skin_type": "oily",
        "budget_min": 0,
        "budget_max": 50,  # Very low budget
        "style_goal": "测试",
    }

    analyze_resp = client.post(
        "/api/analyze",
        files={"image": ("face.png", BytesIO(b"fake-png"), "image/png")},
        data={"user_preferences": json.dumps(prefs, ensure_ascii=False)},
    )
    task_id = analyze_resp.json()["task_id"]

    result_resp = client.get(f"/api/result/{task_id}")
    products = result_resp.json()["result"]["product_recommendations"]
    for p in products:
        assert p["price_cny"] <= 50, f"Product {p['name']} price {p['price_cny']} exceeds budget 50"


def test_sensitive_skin_products_have_risk_notes(client: TestClient) -> None:
    """Sensitive skin users should see risk notes on skincare/base products."""
    prefs = {
        "age_range": "25-30",
        "scenario": "daily_work",
        "skin_type": "sensitive",
        "budget_min": 100,
        "budget_max": 500,
        "style_goal": "适合敏感肌的日常妆容",
    }

    analyze_resp = client.post(
        "/api/analyze",
        files={"image": ("face.png", BytesIO(b"fake-png"), "image/png")},
        data={"user_preferences": json.dumps(prefs, ensure_ascii=False)},
    )
    task_id = analyze_resp.json()["task_id"]

    result_resp = client.get(f"/api/result/{task_id}")
    products = result_resp.json()["result"]["product_recommendations"]
    for p in products:
        if p["category"] in ("skincare", "base_makeup", "base"):
            assert p.get("risk_note"), (
                f"Sensitive skin user: {p['category']} product {p['name']} should have risk_note"
            )


def test_result_has_no_prohibited_expressions(client: TestClient) -> None:
    """Result must not contain prohibited expressions like '你长得像她'."""
    prefs = {
        "age_range": "25-30",
        "scenario": "daily_work",
        "skin_type": "normal",
        "budget_min": 100,
        "budget_max": 300,
        "style_goal": "测试禁止词检查",
    }

    analyze_resp = client.post(
        "/api/analyze",
        files={"image": ("face.png", BytesIO(b"fake-png"), "image/png")},
        data={"user_preferences": json.dumps(prefs, ensure_ascii=False)},
    )
    task_id = analyze_resp.json()["task_id"]

    result_resp = client.get(f"/api/result/{task_id}")
    result_text = json.dumps(result_resp.json(), ensure_ascii=False)

    prohibited = [
        "你长得像", "长得像", "照着画", "学她的眼妆", "学她的唇色",
        "照着这个博主", "你的脸型缺点", "你的五官缺陷",
    ]
    for phrase in prohibited:
        assert phrase not in result_text, f"Prohibited phrase found: {phrase}"


def test_budget_validation_fails(client: TestClient) -> None:
    """budget_min > budget_max should fail validation."""
    prefs = {
        "age_range": "25-30",
        "scenario": "daily_work",
        "skin_type": "normal",
        "budget_min": 500,
        "budget_max": 100,  # Invalid
        "style_goal": "测试",
    }

    response = client.post(
        "/api/analyze",
        files={"image": ("face.png", BytesIO(b"fake-png"), "image/png")},
        data={"user_preferences": json.dumps(prefs, ensure_ascii=False)},
    )
    assert response.status_code == 422


def test_deterministic_results(client: TestClient) -> None:
    """Same task retrieved twice gives the same result. Mock embeddings
    are deterministic given the same image_id, but different uploads get
    different UUIDs so cross-task comparison is not guaranteed."""
    prefs = {
        "age_range": "25-30",
        "scenario": "daily_work",
        "skin_type": "normal",
        "budget_min": 100,
        "budget_max": 300,
        "style_goal": "确定性测试",
    }
    data = {
        "user_preferences": json.dumps(prefs, ensure_ascii=False),
    }

    resp = client.post(
        "/api/analyze",
        files={"image": ("face.png", BytesIO(b"fake-png"), "image/png")},
        data=data,
    )
    task_id = resp.json()["task_id"]

    # Same task fetched twice should return identical result
    result1 = client.get(f"/api/result/{task_id}").json()["result"]
    result2 = client.get(f"/api/result/{task_id}").json()["result"]
    assert result1 == result2
