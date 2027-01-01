import json
import socket

import pytest
from jarvis import gemini_probe as probe


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    def no_network(*args, **kwargs):
        pytest.fail("A fixture attempted to use the network")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    monkeypatch.setattr(socket, "getaddrinfo", no_network)
    for key in [
        "GOOGLE_API_KEY",
        "GOOGLE_GENAI_USE_ENTERPRISE",
        "GOOGLE_GENAI_HTTP_CLIENT",
        "GEMINI_API_KEY",
        "GEMINI_MODEL",
        "ALLOW_PAID_MODELS",
    ]:
        monkeypatch.delenv(key, raising=False)


def test_configuration_and_consent(monkeypatch):
    assert probe.probe().status == "authorization_required"
    assert probe.probe(send_once=True).status == "authorization_required"
    assert probe.check_config() == "missing_or_unreviewed_model"
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    assert probe.check_config() == "missing_key"
    monkeypatch.setenv("GEMINI_API_KEY", "synthetic")
    assert probe.check_config() == "configured"
    assert probe.probe(free_confirmed=True).status == "authorization_required"
    monkeypatch.setenv("ALLOW_PAID_MODELS", "true")
    assert probe.probe(free_confirmed=True, send_once=True).status == "paid_mode_refused"


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        (200, "verified"),
        (200, "unexpected_reply"),
        (401, "unauthorized"),
        (403, "forbidden"),
        (404, "model_unavailable"),
        (429, "quota_exhausted"),
        (503, "provider_unavailable"),
        (None, "timeout"),
        (201, "unexpected_reply"),
    ],
)
def test_sdk_single_synthetic_request(monkeypatch, code, expected):
    pytest.importorskip("google.genai")
    import httpx2

    calls = []

    def respond(self, request):
        calls.append(request)
        if code is None:
            raise httpx2.ReadTimeout("fixture")
        payload = (
            {
                "candidates": [
                    {
                        "content": {
                            "role": "model",
                            "parts": [{"text": "JARVIS_OK" if expected == "verified" else "other"}],
                        },
                        "finishReason": "STOP",
                    }
                ]
            }
            if code < 300
            else {"error": {"code": code, "message": "fixture"}}
        )
        return httpx2.Response(code, json=payload, request=request)

    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    monkeypatch.setenv("GEMINI_API_KEY", "synthetic")
    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", respond)
    result = probe.probe(free_confirmed=True, send_once=True)
    assert len(calls) == 1
    req = calls[0]
    assert req.url.host == "generativelanguage.googleapis.com" and req.method == "POST"
    assert "synthetic" not in str(req.url)
    body = json.loads(req.content)
    assert "tools" not in body
    assert body["contents"][0]["parts"] == [{"text": probe.PROMPT}]
    assert (result.status, result.http_status) == (expected, code)
