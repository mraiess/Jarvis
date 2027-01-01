import json
import socket

import pytest
from jarvis import gemini_probe as probe


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setenv("JARVIS_DB", str(tmp_path / "quota.sqlite"))
    monkeypatch.chdir(tmp_path)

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
        "GEMINI_PROBE_RPM",
        "GEMINI_PROBE_TPM",
        "GEMINI_PROBE_RPD",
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
    again = probe.probe(free_confirmed=True, send_once=True)
    assert again.status == ("provider_cooldown" if code == 429 else "local_minute_limit")
    assert len(calls) == 1


def test_reservations_are_atomic():
    from concurrent.futures import ThreadPoolExecutor

    from jarvis.db import migrate
    from jarvis.quota import LimitReached, reserve, usage

    migrate()

    def attempt(_):
        try:
            return reserve("fixture")
        except LimitReached:
            return None

    with ThreadPoolExecutor(5) as pool:
        assert len([key for key in pool.map(attempt, range(5)) if key]) == 1
    migrate()
    assert usage()["attempts"] == 1 and usage()["last"]["result"] == "unknown"


def test_minute_tokens_and_cooldown(monkeypatch):
    from jarvis.db import migrate
    from jarvis.quota import LimitReached, record, reserve

    migrate()
    monkeypatch.setenv("GEMINI_PROBE_RPM", "4")
    now = 1800000000
    key = reserve("fixture", now)
    record(key, "verified", 120, 400, now)
    with pytest.raises(LimitReached, match="local_minute_limit"):
        reserve("fixture", now + 5)
    for seconds in (60, 120):
        now += seconds
        key = reserve("fixture", now)
        record(key, "quota_exhausted", 80, now=now)
    with pytest.raises(LimitReached, match="provider_cooldown"):
        reserve("fixture", now + 90)
    assert reserve("fixture", now + 121)


def test_daily_boundary_and_stop(monkeypatch):
    from datetime import datetime

    from jarvis.core import set_paused
    from jarvis.db import connect, migrate
    from jarvis.quota import PACIFIC, LimitReached, reserve

    migrate()
    monkeypatch.setenv("GEMINI_PROBE_RPD", "1")
    end = datetime(2030, 7, 18, 23, 57, tzinfo=PACIFIC).timestamp()
    reserve("fixture", end)
    with pytest.raises(LimitReached, match="local_daily_limit"):
        reserve("fixture", end + 90)
    assert reserve("fixture", end + 181)
    with connect() as db:
        set_paused(db, True)
    with pytest.raises(LimitReached, match="system_paused"):
        reserve("fixture", end + 3600)
    monkeypatch.setenv("GEMINI_PROBE_RPD", "0")
    with pytest.raises(LimitReached, match="invalid_local_budget"):
        reserve("fixture", end + 3600)
