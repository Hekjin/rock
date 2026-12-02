from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(autouse=True)
def clear_dependency_overrides() -> Generator[None]:
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def teacher() -> dict[str, str]:
    return {"X-User-Email": "teacher@demo.kz"}


@pytest.fixture
def student() -> dict[str, str]:
    return {"X-User-Email": "student@demo.kz"}
