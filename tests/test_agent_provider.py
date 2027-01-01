import json

import pytest
from jarvis import cloud, gemini_probe
from jarvis.db import connect
from test_agent import advance, decide, draft, finish, start, status
from test_integrations import FINISH, VERIFY, save

PLAN = {
    "version": 1,
    "steps": [
        {"tool": tool, "after": [] if tool != "search" else ["inspect"], "effort": 2}
        for tool in ("docs", "inspect", "search")
    ],
}


@pytest.fixture
def enrolled(owner, monkeypatch, project):
    save(owner)
    monkeypatch.setattr(gemini_probe, "probe", lambda **kw: gemini_probe.Result("verified"))
    owner.post("integrations/test", json=VERIFY).raise_for_status()
    owner.post("integrations/finish", json={**FINISH, "tpm": 2048}).raise_for_status()
    return {**project, "provider": "gemini"}


def test_structured_sdk(owner, monkeypatch, enrolled):
    pytest.importorskip("google.genai")
    import httpx2

    calls = []

    def transport(self, request):
        calls.append(request)
        return httpx2.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {"role": "model", "parts": [{"text": json.dumps(PLAN)}]},
                        "finishReason": "STOP",
                    }
                ],
                "usageMetadata": {"totalTokenCount": 120},
            },
            request=request,
        )

    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", transport)
    m = draft(owner, enrolled)
    assert not calls
    decide(owner, m).raise_for_status()
    r = finish(owner, m)
    assert r["state"] == "complete", r["agent"]["reason"]
    assert len(calls) == 1
    body = json.loads(calls[0].content)
    prompt = body["contents"][0]["parts"][0]["text"]
    assert prompt == m["agent"]["prompt"] and enrolled["goal"] in prompt
    assert "Northwind" not in prompt and enrolled["project"] not in prompt and "tools" not in body
    assert body["generationConfig"]["responseMimeType"] == "application/json"
    assert body["generationConfig"]["responseJsonSchema"]["type"] == "object"
    assert r["steps"][1]["tool"] == "docs" and r["steps"][3]["deps"] == [3]
    assert owner.get("system").json()["probe"]["tokens"] == 120


@pytest.mark.parametrize(
    "value,expected",
    [
        ("not json", "malformed_plan"),
        ({"version": 1, "steps": [{"tool": "shell", "after": [], "effort": 1}]}, "malformed_plan"),
        ({**PLAN, "path": "../other"}, "malformed_plan"),
        ({"version": 1, "steps": [{"tool": "recall", "after": [], "effort": 1}]}, "invalid_scope"),
        (
            {"version": 1, "steps": [{"tool": "docs", "after": ["docs"], "effort": 1}]},
            "invalid_dependencies",
        ),
        ("quota_exhausted", "quota_exhausted"),
        ("model_unavailable", "model_unavailable"),
        ("unauthorized", "unauthorized"),
        ("transport_error", "transport_error"),
    ],
)
def test_rejection(owner, monkeypatch, enrolled, value, expected):
    calls = []

    def send(*args, **kwargs):
        calls.append(1)
        if isinstance(value, str) and value != "not json":
            raise cloud.ProviderError(value)
        return json.dumps(value), 42

    monkeypatch.setattr(cloud, "generate", send)
    r = finish(owner, start(owner, enrolled))
    assert r["state"] == "blocked" and r["agent"]["reason"] == expected and calls == [1]


def test_quota(owner, monkeypatch, enrolled):
    with connect() as db:
        db.execute("UPDATE integration SET tpm=256")
    monkeypatch.setattr(cloud, "generate", lambda *a, **kw: pytest.fail("unexpected network"))
    r = finish(owner, start(owner, enrolled))
    assert r["agent"]["reason"] == "local_minute_limit"


def test_revoke(owner, enrolled):
    m = draft(owner, enrolled)
    owner.post("integrations/offline")
    assert decide(owner, m).status_code == 409
    assert owner.post("agent", json=enrolled).status_code == 409


def test_cancel_during_request(owner, monkeypatch, enrolled):
    m = start(owner, enrolled)

    def send(*args, **kwargs):
        decide(owner, m, "cancel").raise_for_status()
        return json.dumps(PLAN), 42

    monkeypatch.setattr(cloud, "generate", send)
    advance()
    r = status(owner, m)
    assert r["state"] == "cancelled" and len(r["steps"]) == 1


def test_revoke_during_request(owner, monkeypatch, enrolled):
    m = start(owner, enrolled)

    def revoke(*args, **kwargs):
        owner.post("integrations/offline").raise_for_status()
        return json.dumps(PLAN), 25

    monkeypatch.setattr(cloud, "generate", revoke)
    advance()
    result = status(owner, m)
    assert result["state"] == "blocked" and result["agent"]["dispatched"]
    assert len(result["steps"]) == 1
