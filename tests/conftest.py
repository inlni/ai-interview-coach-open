from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

import scoring
from island.api import create_app


@pytest.fixture(autouse=True)
def no_online_service(tmp_path, monkeypatch):
    monkeypatch.setattr(scoring, "ROOT", tmp_path)
    for name in ("INTERVIEW_API_KEY", "INTERVIEW_PROVIDER", "INTERVIEW_MODEL"):
        monkeypatch.delenv(name, raising=False)
    external = Mock(side_effect=AssertionError("测试不能调用真实评分服务"))
    monkeypatch.setattr(scoring.requests, "post", external)
    return external


@pytest.fixture
def application(tmp_path):
    return create_app(tmp_path / "test.sqlite3", static=False)


@pytest.fixture
def client_factory(application):
    def build():
        client = TestClient(application, headers={"X-Interview-Island": "1"})
        response = client.get("/api/boot")
        assert response.status_code == 200
        assert response.headers["Cache-Control"] == "no-store"
        return client

    return build


@pytest.fixture
def client(client_factory):
    return client_factory()
