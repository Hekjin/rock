import json
import logging

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.deps import get_current_user, get_llm_client
from app.llm.client import LLMError
from app.main import app
from app.models.user import User
from app.schemas.ai import GenerateRequest
from app.services.ai_service import PROMPT_VERSION, AIService, build_prompt

SAMPLE_TEXT = (
    "Python is an interpreted high-level programming language. "
    "FastAPI builds fast APIs with automatic OpenAPI schemas. "
    "PostgreSQL stores relational data reliably using ACID transactions."
)


class _StubLLM:
    def __init__(
        self, response: str | None = None, error: Exception | None = None
    ) -> None:
        self.model = "stub-llama"
        self._response = response
        self._error = error

    def generate_json(
        self, system: str | None, prompt: str, schema: dict
    ) -> str:
        assert "<<<" in prompt and ">>>" in prompt
        assert "properties" in schema
        if self._error is not None:
            raise self._error
        return self._response or ""


def test_generate_request_constraints():
    # Too short (< 50 chars) -> ValidationError
    with pytest.raises(ValidationError):
        GenerateRequest(text="Too short text")

    # count > 10 (e.g. 50) -> ValidationError
    with pytest.raises(ValidationError):
        GenerateRequest(text=SAMPLE_TEXT, count=50)

    # Valid defaults
    req = GenerateRequest(text=SAMPLE_TEXT)
    assert req.count == 3
    assert req.language == "kk"


def test_build_prompt_wraps_user_text():
    req = GenerateRequest(text=SAMPLE_TEXT, count=2, language="ru")
    prompt = build_prompt(req)
    assert PROMPT_VERSION == "v1"
    assert f"<<<\n{SAMPLE_TEXT}\n>>>" in prompt
    assert "Question count: 2" in prompt


def test_ai_service_happy_path():
    payload = {
        "questions": [
            {
                "question_text": "What is FastAPI?",
                "options": ["Web framework", "Database", "Browser"],
                "correct_index": 0,
            },
            {
                "question_text": "What does PostgreSQL provide?",
                "options": ["CSS styling", "ACID transactions"],
                "correct_index": 1,
            },
        ]
    }
    service = AIService(llm=_StubLLM(response=json.dumps(payload)))
    res = service.generate_questions(
        GenerateRequest(text=SAMPLE_TEXT, count=2, language="en")
    )

    assert res.source == "ai"
    assert res.model == "stub-llama"
    assert res.warning is None
    assert len(res.questions) == 2


def test_ai_service_fallback_on_llm_error_and_no_text_in_logs(caplog):
    service = AIService(llm=_StubLLM(error=LLMError("connection refused")))
    with caplog.at_level(logging.WARNING):
        res = service.generate_questions(
            GenerateRequest(text=SAMPLE_TEXT, count=3, language="kk")
        )

    assert res.source == "fallback"
    assert res.model is None
    assert res.warning is not None
    assert len(res.questions) == 3
    for q in res.questions:
        assert len(q.options) >= 2
        assert 0 <= q.correct_index < len(q.options)

    assert "LLMError" in caplog.text
    assert SAMPLE_TEXT not in caplog.text


def test_ai_service_fallback_on_invalid_json_and_empty_list(caplog):
    # Invalid JSON -> ValidationError -> fallback
    bad_json_service = AIService(llm=_StubLLM(response="{not valid json"))
    with caplog.at_level(logging.WARNING):
        res_bad = bad_json_service.generate_questions(
            GenerateRequest(text=SAMPLE_TEXT, count=2, language="ru")
        )
    assert res_bad.source == "fallback"
    assert len(res_bad.questions) == 2
    assert SAMPLE_TEXT not in caplog.text

    # Empty questions list -> fallback
    empty_service = AIService(llm=_StubLLM(response=json.dumps({"questions": []})))
    res_empty = empty_service.generate_questions(
        GenerateRequest(text=SAMPLE_TEXT, count=2, language="en")
    )
    assert res_empty.source == "fallback"
    assert len(res_empty.questions) == 2


def test_ai_generate_endpoint_roles_validation_and_fallback():
    payload = {
        "questions": [
            {
                "question_text": "What is FastAPI?",
                "options": ["Web framework", "Database"],
                "correct_index": 0,
            }
        ]
    }
    client = TestClient(app)

    def _as_user(role: str) -> User:
        return User(id=1, username=role, email=f"{role}@demo.kz", role=role)

    try:
        # 1. Teacher + working LLM -> 200 & source="ai"
        app.dependency_overrides[get_current_user] = lambda: _as_user("teacher")
        app.dependency_overrides[get_llm_client] = lambda: _StubLLM(
            response=json.dumps(payload)
        )
        res = client.post(
            "/api/ai/generate-questions",
            json={"text": SAMPLE_TEXT, "count": 1, "language": "en"},
        )
        assert res.status_code == 200
        assert res.json()["source"] == "ai"

        # 2. Ollama unavailable -> 200 & source="fallback" + warning
        app.dependency_overrides[get_llm_client] = lambda: _StubLLM(
            error=LLMError("connection refused")
        )
        res_fb = client.post(
            "/api/ai/generate-questions",
            json={"text": SAMPLE_TEXT, "count": 2, "language": "kk"},
        )
        assert res_fb.status_code == 200
        body_fb = res_fb.json()
        assert body_fb["source"] == "fallback"
        assert body_fb["warning"] is not None
        assert len(body_fb["questions"]) == 2

        # 3. Short text -> 422
        res_short = client.post(
            "/api/ai/generate-questions",
            json={"text": "too short", "count": 2, "language": "kk"},
        )
        assert res_short.status_code == 422

        # 4. Student role -> 403
        app.dependency_overrides[get_current_user] = lambda: _as_user("student")
        res_student = client.post(
            "/api/ai/generate-questions",
            json={"text": SAMPLE_TEXT, "count": 2, "language": "kk"},
        )
        assert res_student.status_code == 403
    finally:
        app.dependency_overrides.clear()
