import os
from pathlib import Path

import pytest
from jarvis import cloud, gemini_probe, recovery
from jarvis.db import migrate

KEY = "fixture-credential-private"
CHOICE = {"provider": "gemini", "model": next(iter(gemini_probe.REVIEWED_MODELS))}
VERIFY = {**CHOICE, "free_confirmed": True}
FINISH = {**CHOICE, "rpm": 2, "rpd": 4, "tpm": 1800}


def save(owner, key=KEY):
    response = owner.put("integrations/key", json={"provider": "gemini", "key": key})
    assert key not in response.text
    return response


def test_setup(owner, monkeypatch, caplog):
    pytest.importorskip("google.genai")
    import httpx2

    sent = []

    def transport(self, request):
        assert request.headers["x-goog-api-key"] == KEY
        assert KEY not in str(request.url)
        assert gemini_probe.PROMPT.encode() in request.content
        assert CHOICE["model"] in str(request.url)
        sent.append(1)
        return httpx2.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {"role": "model", "parts": [{"text": "JARVIS_OK"}]},
                        "finishReason": "STOP",
                    }
                ]
            },
            request=request,
        )

    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", transport)
    assert owner.get("integrations").json()["state"] == "first"
    assert save(owner, "invalid").status_code == 422
    slot = save(owner).json()["identifier"]
    assert owner.post("integrations/test", json=CHOICE).status_code == 422
    assert owner.post("integrations/finish", json=FINISH).status_code == 409
    assert not sent
    assert owner.post("integrations/test", json=VERIFY).json()["verified"] == [CHOICE["model"]]
    assert owner.post("integrations/finish", json={**FINISH, "rpm": 10}).status_code == 422
    assert owner.post("integrations/finish", json=FINISH).json()["state"] == "active"
    migrate()
    config = owner.get("system").json()["integration"]
    assert config["identifier"] == slot and config["tpm"] == 1800 and config["verified"]
    path = Path(os.environ["JARVIS_DB"])
    snapshot = recovery.snapshot(path)
    assert KEY.encode() not in snapshot and slot[-6:].encode() not in snapshot
    assert KEY not in caplog.text
    for f in path.parent.rglob("*"):
        if f.is_file():
            assert KEY.encode() not in f.read_bytes()

    def answer(model, prompt, credential):
        assert credential == KEY
        return "Answer", 8

    monkeypatch.setattr(cloud, "generate", answer)
    prompt = {"text": "hello"}
    nonce = owner.post("cloud/preview", json=prompt).json()["nonce"]
    assert nonce and owner.post("cloud/send", json={**prompt, "nonce": nonce}).is_success
    nonce = owner.post("cloud/preview", json=prompt).json()["nonce"]
    changed = save(owner, KEY + "2").json()
    assert changed["identifier"] != slot and not changed["verified"]
    assert owner.post("cloud/send", json={**prompt, "nonce": nonce}).status_code == 409
    assert not owner.delete("integrations/key").json()["identifier"]
    assert len(list(Path(os.environ["JARVIS_KEY_DIR"]).glob("*"))) == 1
    assert sent == [1]


@pytest.mark.parametrize(
    "reason", ["transport_error", "model_unavailable", "quota_exhausted", "unauthorized"]
)
def test_fail_closed(owner, monkeypatch, reason):
    save(owner)
    monkeypatch.setattr(gemini_probe, "probe", lambda **kwargs: gemini_probe.Result(reason))
    assert owner.post("integrations/test", json=VERIFY).json()["result"] == reason
    assert owner.post("integrations/finish", json=FINISH).status_code == 409
    assert owner.post("integrations/offline").json()["state"] == "offline"
    assert not owner.post("cloud/preview", json={"text": "hello"}).json()["nonce"]
    assert owner.post("auth/logout").is_success
    assert owner.get("integrations").status_code == 401
    assert save(owner).status_code == 401


def test_relaunch_offline_and_superseded_probe(owner, monkeypatch):
    from fastapi.testclient import TestClient
    from jarvis import api, integrations

    slot = save(owner).json()["identifier"]
    monkeypatch.setattr(gemini_probe, "probe", lambda **kw: gemini_probe.Result("verified"))
    owner.post("integrations/test", json=VERIFY).raise_for_status()
    owner.post("integrations/finish", json=FINISH).raise_for_status()
    with TestClient(api.app, base_url="http://testserver/api/v1/") as relaunched:
        assert relaunched.get("integrations").status_code == 401
        relaunched.headers["X-Jarvis-Request"] = "1"
        relaunched.post("auth/login", json={"password": "synthetic"}).raise_for_status()
        config = relaunched.get("integrations").json()
        assert config["state"] == "active" and config["identifier"] == slot

        def late(**kw):
            integrations.offline()
            return gemini_probe.Result("verified")

        monkeypatch.setattr(gemini_probe, "probe", late)
        assert relaunched.post("integrations/test", json=VERIFY).status_code == 409
        config = relaunched.get("integrations").json()
        assert config["state"] == "offline" and not config["verified"]


@pytest.mark.parametrize("mode", ["echo", "exception"])
def test_redacted_provider_failure(owner, monkeypatch, caplog, mode):
    save(owner)
    monkeypatch.setattr(gemini_probe, "probe", lambda **kw: gemini_probe.Result("verified"))
    owner.post("integrations/test", json=VERIFY).raise_for_status()
    owner.post("integrations/finish", json=FINISH).raise_for_status()

    def faulty(model, prompt, credential):
        if mode == "echo":
            return credential, 8
        raise LookupError(credential)

    monkeypatch.setattr(cloud, "generate", faulty)
    nonce = owner.post("cloud/preview", json={"text": "hello"}).json()["nonce"]
    response = owner.post("cloud/send", json={"text": "hello", "nonce": nonce})
    assert response.status_code == 503 and KEY not in response.text + caplog.text
    assert KEY not in owner.get("events").text + owner.get("conversations").text


def test_proxy_receipt_and_incomplete_answer(owner, monkeypatch):
    pytest.importorskip("google.genai")
    import httpx2

    monkeypatch.setenv("ALL_PROXY", "socks5://127.0.0.1:9")
    monkeypatch.setenv("HTTPS_PROXY", "socks5://127.0.0.1:9")

    def transport(self, request):
        return httpx2.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {"role": "model", "parts": [{"text": "JARVIS_OK"}]},
                        "finishReason": "MAX_TOKENS",
                    }
                ]
            },
            request=request,
        )

    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", transport)
    save(owner)
    data = owner.post("integrations/test", json=VERIFY).json()
    assert data["result"] == "unexpected_reply" and not data["verified"]
    assert data["receipt"]["http"] == 200 and data["receipt"]["latency"] >= 0
    assert data["billing"] == "unverified"
    assert not save(owner, KEY + "2").json()["receipt"]
