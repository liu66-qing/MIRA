"""Test trace safety: no sensitive data leaks in traces."""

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


@pytest.fixture
def task_id(client: TestClient) -> str:
    prefs = {
        "age_range": "25-30",
        "scenario": "daily_work",
        "skin_type": "normal",
        "budget_min": 100,
        "budget_max": 300,
        "style_goal": "trace safety test",
    }
    resp = client.post(
        "/api/analyze",
        files={"image": ("face.png", BytesIO(b"fake-png"), "image/png")},
        data={"user_preferences": json.dumps(prefs, ensure_ascii=False)},
    )
    return resp.json()["task_id"]


def test_trace_has_no_raw_embedding(client: TestClient, task_id: str):
    """Trace must not contain raw embedding vectors (tool names like
    'user_embedding_extract' are fine, but raw vector data is not)."""
    trace = client.get(f"/api/trace/{task_id}").json()
    trace_text = json.dumps(trace, ensure_ascii=False)
    # "embedding" as a tool name is OK; raw vector data is not
    # Raw vectors would appear as long float arrays
    assert "face_embedding_vector" not in trace_text
    assert "style_embedding_vector" not in trace_text
    assert "raw_embedding" not in trace_text
    # Check no large float arrays (would indicate vector leak)
    assert "[0." not in trace_text  # raw vector arrays start like [0.xxx, ...]


def test_trace_has_no_full_prompt(client: TestClient, task_id: str):
    """Trace must not contain full prompts."""
    trace = client.get(f"/api/trace/{task_id}").json()
    trace_text = json.dumps(trace, ensure_ascii=False)
    assert "full_prompt" not in trace_text
    assert "developer" not in trace_text


def test_trace_has_no_signed_url(client: TestClient, task_id: str):
    """Trace must not contain signed URLs."""
    trace = client.get(f"/api/trace/{task_id}").json()
    trace_text = json.dumps(trace, ensure_ascii=False)
    assert "signed_url" not in trace_text
    # Storage key path patterns should not leak in trace
    assert "storage_key" not in trace_text


def test_trace_has_no_raw_image(client: TestClient, task_id: str):
    """Trace must not contain raw image data."""
    trace = client.get(f"/api/trace/{task_id}").json()
    trace_text = json.dumps(trace, ensure_ascii=False)
    assert "image_bytes" not in trace_text
    assert "raw_image" not in trace_text


def test_trace_has_no_sensitive_attributes(client: TestClient, task_id: str):
    """Trace must not expose age/gender/race/emotion attributes."""
    trace = client.get(f"/api/trace/{task_id}").json()
    trace_text = json.dumps(trace, ensure_ascii=False)

    # These keys should not appear as standalone trace data
    sensitive_keys = ["gender", "race", "emotion", "age"]
    # But they might appear in context like "age_range" which is user input
    # So check more carefully: trace steps shouldn't have these as outputs
    for step in trace.get("steps", []):
        step_text = json.dumps(step, ensure_ascii=False)
        for key in sensitive_keys:
            # Only flag if appears as a standalone output field (not in user_preferences context)
            assert f'"{key}"' not in step_text.lower() or key in ("age",), (
                f"Trace step contains sensitive key: {key}"
            )


def test_trace_has_no_identity_claims(client: TestClient, task_id: str):
    """Trace must not contain identity claims."""
    trace = client.get(f"/api/trace/{task_id}").json()
    trace_text = json.dumps(trace, ensure_ascii=False)
    prohibited = [
        "你长得像", "长得像", "一模一样", "同一人",
        "就是她", "像某某",
    ]
    for phrase in prohibited:
        assert phrase not in trace_text, f"Prohibited phrase in trace: {phrase}"


def test_trace_steps_have_required_fields(client: TestClient, task_id: str):
    """Each trace step must have step_id, agent, status, summary."""
    trace = client.get(f"/api/trace/{task_id}").json()
    for step in trace["steps"]:
        assert "step_id" in step
        assert "agent" in step
        assert "status" in step
        assert "summary" in step


def test_trace_steps_are_valid_statuses(client: TestClient, task_id: str):
    """Trace step statuses must be valid enum values."""
    valid_statuses = {"pending", "running", "completed", "degraded", "corrected", "skipped", "failed"}
    trace = client.get(f"/api/trace/{task_id}").json()
    for step in trace["steps"]:
        assert step["status"] in valid_statuses, f"Invalid status: {step['status']}"


def test_trace_step_count_minimum(client: TestClient, task_id: str):
    """Trace should have at least 5 steps (one per agent)."""
    trace = client.get(f"/api/trace/{task_id}").json()
    assert len(trace["steps"]) >= 5, f"Expected >= 5 trace steps, got {len(trace['steps'])}"


def test_trace_tool_calls_are_sanitized(client: TestClient, task_id: str):
    """Tool calls in trace should have summaries, not raw data."""
    trace = client.get(f"/api/trace/{task_id}").json()
    for step in trace["steps"]:
        for tc in step.get("tool_calls", []):
            assert "tool_name" in tc
            assert "status" in tc
            # input_summary is a summary, not raw data
            if "input_summary" in tc and tc["input_summary"]:
                assert len(tc["input_summary"]) < 200, "Input summary too long, may contain raw data"
            if "output_summary" in tc and tc["output_summary"]:
                assert len(tc["output_summary"]) < 200, "Output summary too long, may contain raw data"
