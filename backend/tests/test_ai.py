import json
from typing import Annotated

import pytest
from fastapi import Header

from app.core.deps import get_ai_service, get_current_user
from app.llm.client import LLMError
from app.main import app
from app.models.user import User
from app.schemas.ai import GenerateRequest
from app.services.ai_service import AIService, build_fallback_questions

TEXT = (
    "Python is an interpreted high-level programming language. "
    "FastAPI builds fast web APIs with OpenAPI and Pydantic validation. "
    "PostgreSQL stores relational data reliably using ACID transactions."
)


class FakeLLMClient:
    model = "fake-llama"

    def generate_json(self, system, prompt, schema):
        return json.dumps(
            {
                "questions": [
                    {
                        "question_text": "What does FastAPI use for validation?",
                        "options": ["Pydantic", "jQuery", "FTP"],
                        "correct_index": 0,
                    },
                    {
                        "question_text": "Which database provides ACID transactions?",
                        "options": ["HTML", "PostgreSQL", "CSS"],
                        "correct_index": 1,
                    },
                ]
            }
        )


class BrokenLLM:
    model = "broken"

    def generate_json(self, system, prompt, schema):
        raise LLMError("Ollama іске қосылмаған")


class InvalidJsonLLM:
    model = "invalid-json"

    def generate_json(self, system, prompt, schema):
        return "{not-valid-json"


class OutOfRangeIndexLLM:
    model = "bad-index"

    def generate_json(self, system, prompt, schema):
        return json.dumps(
            {
                "questions": [
                    {
                        "question_text": "Question with invalid correct_index",
                        "options": ["Option A", "Option B"],
                        "correct_index": 5,
                    }
                ]
            }
        )


def use_llm(llm) -> None:
    app.dependency_overrides[get_ai_service] = lambda: AIService(llm)


@pytest.fixture(autouse=True)
def _stub_auth_user() -> None:
    """Resolve user from X-User-Email without requiring a live Postgres instance."""
    roles = {
        "admin@demo.kz": "admin",
        "teacher@demo.kz": "teacher",
        "student@demo.kz": "student",
    }

    def _fake_user(
        x_user_email: Annotated[str | None, Header(alias="X-User-Email")] = None,
    ) -> User:
        email = x_user_email or "teacher@demo.kz"
        role = roles.get(email, "student")
        return User(id=1, username=role, email=email, role=role)

    app.dependency_overrides[get_current_user] = _fake_user


def test_generate_with_fake_llm(client, teacher):
    use_llm(FakeLLMClient())
    r = client.post(
        "/api/ai/generate-questions",
        json={"text": TEXT, "count": 2},
        headers=teacher,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["source"] == "ai"
    assert body["model"] == "fake-llama"
    assert body["warning"] is None
    assert len(body["questions"]) == 2


def test_llm_down_uses_fallback(client, teacher):
    use_llm(BrokenLLM())
    r = client.post(
        "/api/ai/generate-questions",
        json={"text": TEXT, "count": 2},
        headers=teacher,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["source"] == "fallback"
    assert body["warning"]
    assert len(body["questions"]) == 2


def test_invalid_llm_json_is_rejected(client, teacher):
    use_llm(InvalidJsonLLM())
    r_bad_json = client.post(
        "/api/ai/generate-questions",
        json={"text": TEXT, "count": 2},
        headers=teacher,
    )
    assert r_bad_json.status_code == 200
    assert r_bad_json.json()["source"] == "fallback"

    use_llm(OutOfRangeIndexLLM())
    r_bad_idx = client.post(
        "/api/ai/generate-questions",
        json={"text": TEXT, "count": 2},
        headers=teacher,
    )
    assert r_bad_idx.status_code == 200
    assert r_bad_idx.json()["source"] == "fallback"


def test_students_cannot_use_ai(client, student):
    use_llm(FakeLLMClient())
    r = client.post(
        "/api/ai/generate-questions",
        json={"text": TEXT, "count": 2},
        headers=student,
    )
    assert r.status_code == 403


def test_too_short_text_returns_422(client, teacher):
    use_llm(FakeLLMClient())
    r = client.post(
        "/api/ai/generate-questions",
        json={"text": "too short", "count": 2},
        headers=teacher,
    )
    assert r.status_code == 422


def test_fallback_answer_is_in_options():
    req = GenerateRequest(text=TEXT, count=4, language="kk")
    questions = build_fallback_questions(req)
    assert len(questions) == 4
    for q in questions:
        assert len(q.options) >= 2
        assert 0 <= q.correct_index < len(q.options)
