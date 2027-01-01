import pytest
from fastapi.testclient import TestClient
from jarvis import api


@pytest.fixture(autouse=True)
def private_keys(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_KEY_DIR", str(tmp_path / "keys"))
    monkeypatch.delenv("JARVIS_KEY_STORE", raising=False)


@pytest.fixture
def owner(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DB", str(tmp_path / "demo.sqlite"))
    monkeypatch.setattr(api, "_hash", api.hasher.hash("synthetic"))
    with TestClient(api.app, base_url="http://testserver/api/v1/") as client:
        assert client.get("inbox").status_code == 401
        client.headers["X-Jarvis-Request"] = "1"
        assert client.post("auth/login", json={"password": "synthetic"}).is_success
        yield client
