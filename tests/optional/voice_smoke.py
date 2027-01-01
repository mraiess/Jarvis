"""Real local speech pipeline with generated English phrases, entirely in memory."""

import ctypes as c
import subprocess
from pathlib import Path

import espeakng_loader
import pytest
from jarvis import voice
from test_voice import bot, exercise_speech  # noqa: F401


@pytest.fixture(scope="module")
def synth():
    lib = c.CDLL(espeakng_loader.get_library_path())
    root = Path(espeakng_loader.get_data_path()).parent
    # AUDIO_OUTPUT_SYNCHRONOUS returns samples through the callback without playback.
    rate = lib.espeak_Initialize(2, 0, str(root).encode(), 0)
    assert rate > 0
    pcm = bytearray()

    @c.CFUNCTYPE(c.c_int, c.c_void_p, c.c_int, c.c_void_p)
    def collect(ptr, n, events):
        if ptr:
            pcm.extend(c.string_at(ptr, n * 2))
        return 0

    lib.espeak_SetSynthCallback(collect)
    assert lib.espeak_SetVoiceByName(b"en-us") == 0

    def generate(text):
        pcm.clear()
        assert lib.espeak_Synth(text.encode(), len(text) + 1, 0, 1, 0, 1, None, None) == 0
        return subprocess.check_output(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "s16le",
                "-ar",
                str(rate),
                "-ac",
                "1",
                "-i",
                "pipe:0",
                "-c:a",
                "libopus",
                "-f",
                "ogg",
                "pipe:1",
            ],
            input=pcm,
            timeout=5,
        )

    yield generate
    lib.espeak_Terminate()


@pytest.mark.parametrize(
    ("phrase", "expected"),
    [
        ("system status", "Worker unconfirmed."),
        ("list tasks", "Pending local reminders · 1"),
        ("help me", voice.GUIDE),
        ("delete everything", voice.UNAVAILABLE),
    ],
)
def test_english_query(bot, synth, phrase, expected):  # noqa: F811
    audio = synth(phrase)
    pcm = voice.normalize(audio, 1)
    assert 6400 <= len(pcm) <= 64000
    exercise_speech(bot, audio, expected)


def test_duration_bound(synth):
    audio = synth("system status " * 14)
    with pytest.raises(voice.InvalidAudio):
        voice.normalize(audio, 10)


@pytest.mark.usefixtures("bot")
def test_desktop_local_query(synth, monkeypatch):
    from fastapi.testclient import TestClient
    from jarvis import api

    monkeypatch.setattr(api, "_hash", api.hasher.hash("fixture"))
    monkeypatch.setenv("JARVIS_LOCAL_VOICE", "1")
    with TestClient(api.app) as client:
        assert client.post("/api/v1/auth/login", json={"password": "fixture"}).is_success
        assert client.get("/api/v1/system").json()["local_voice"]
        data = voice.normalize(synth("system status"), 1)
        result = client.post(
            "/api/v1/voice/query",
            content=data,
            headers={"Content-Type": "application/octet-stream", "X-Jarvis-Request": "1"},
        )
        assert result.json()["content"] == "Local jobs enabled. Worker unconfirmed."


@pytest.fixture
def pc(bot, monkeypatch):  # noqa: F811
    from fastapi.testclient import TestClient
    from jarvis import api

    monkeypatch.setattr(api, "_hash", api.hasher.hash("synthetic"))
    monkeypatch.setenv("JARVIS_LOCAL_VOICE", "1")
    with TestClient(
        api.app, base_url="http://127.0.0.1/api/v1/", client=("127.0.0.1", 9011)
    ) as client:
        client.headers["X-Jarvis-Request"] = "1"
        client.post("auth/login", json={"password": "synthetic"}).raise_for_status()
        yield client


def ticket(pc, **args):
    return (
        pc.post("voice/ticket", json={"model": "local", **args}).raise_for_status().json()["ticket"]
    )


def channel(pc, origin="http://127.0.0.1"):
    return pc.websocket_connect("ws://127.0.0.1/api/v1/voice/stream", headers={"origin": origin})


def test_offline_stream(pc, synth):
    data = voice.normalize(synth("system status"), 1)
    key = ticket(pc)
    with channel(pc) as ws:
        ws.send_text(key)
        assert ws.receive_json()["type"] == "ready"
        ws.send_text("start")
        assert ws.receive_json()["type"] == "listening"
        for i in range(0, len(data), 3200):
            ws.send_bytes(data[i : i + 3200])
        ws.send_text("end")
        events = []
        while (msg := ws.receive_json())["type"] != "done":
            events.append(msg)
        assert any(e["type"] == "interim" for e in events)
        assert events[-2] == {"type": "input", "text": "system status"}
        assert "Worker unconfirmed" in events[-1]["text"]
        ws.send_text("stop")
        assert ws.receive()["type"] == "websocket.close"
    with channel(pc) as ws:
        ws.send_text(key)
        assert ws.receive_json()["reason"] == "invalid_ticket"


def test_stream_auth(pc):
    from starlette.websockets import WebSocketDisconnect

    with pytest.raises(WebSocketDisconnect), channel(pc, "http://different.invalid"):
        pytest.fail("cross-origin")
    assert pc.post("voice/ticket", json={"model": "local", "language": "fr"}).status_code == 409
    key = ticket(pc)
    with channel(pc) as ws:
        ws.send_text(key)
        assert ws.receive_json()["type"] == "ready"
        pc.post("stop").raise_for_status()
        pc.post("resume").raise_for_status()
        assert ws.receive_json()["reason"] == "authorization_revoked"
    pc.post("auth/logout").raise_for_status()
    assert pc.post("voice/ticket", json={"model": "local"}).status_code == 401


def test_stream_limits(pc):
    key = ticket(pc)
    with channel(pc) as ws:
        ws.send_text(key)
        assert ws.receive_json()["type"] == "ready"
        ws.send_text("start")
        assert ws.receive_json()["type"] == "listening"
        ws.send_bytes(bytes(16002))
        assert ws.receive_json()["reason"] == "invalid_or_short_turn"


@pytest.fixture
def enrolled_voice(pc, monkeypatch):
    from jarvis import gemini_probe, stream_voice
    from test_integrations import FINISH, VERIFY, save

    monkeypatch.setenv("JARVIS_GEMINI_LIVE", "1")
    monkeypatch.setattr(stream_voice, "getproxies", dict)
    save(pc)
    monkeypatch.setattr(gemini_probe, "probe", lambda **kw: gemini_probe.Result("verified"))
    pc.post("integrations/test", json=VERIFY).raise_for_status()
    pc.post("integrations/finish", json=FINISH).raise_for_status()
    return {"model": stream_voice.MODEL, "free_confirmed": True}


@pytest.mark.parametrize("language", ["fr", "ary", "en"])
def test_live_synthetic(pc, monkeypatch, enrolled_voice, language):
    import asyncio
    from contextlib import asynccontextmanager

    from google.genai import types
    from jarvis import stream_voice

    calls = []

    @asynccontextmanager
    async def synthetic(key, lang):
        assert lang == language
        signal = asyncio.Event()

        class Fake:
            async def send_realtime_input(self, **kwargs):
                calls.append(next(iter(kwargs)))
                if "activity_end" in kwargs:
                    signal.set()

            async def receive(self):
                await signal.wait()
                signal.clear()
                yield types.LiveServerMessage(
                    server_content={
                        "input_transcription": {"text": "fixture"},
                        "output_transcription": {"text": "response"},
                        "model_turn": {
                            "parts": [
                                {
                                    "inline_data": {
                                        "data": bytes(48),
                                        "mime_type": "audio/pcm;rate=24000",
                                    }
                                }
                            ]
                        },
                        "turn_complete": True,
                    }
                )

        try:
            yield Fake()
        finally:
            calls.append("closed")

    monkeypatch.setattr(stream_voice, "provider", synthetic)
    assert pc.post("voice/ticket", json={"model": stream_voice.MODEL}).status_code == 409
    key = ticket(pc, language=language, **enrolled_voice)
    with channel(pc) as ws:
        ws.send_text(key)
        assert ws.receive_json()["type"] == "ready"
        for i in range(3):
            ws.send_text("start")
            assert ws.receive_json()["turn"] == i + 1
            ws.send_bytes(bytes(6400))
            ws.send_text("end")
            assert ws.receive_json()["text"] == "fixture"
            assert ws.receive_json()["text"] == "response"
            assert ws.receive_bytes() == bytes(48)
            assert ws.receive_json()["type"] == "done"
        ws.send_text("start")
        assert ws.receive_json()["type"] == "error"
    assert calls == ["activity_start", "audio", "activity_end"] * 3 + ["closed"]
    key = ticket(pc, **enrolled_voice)
    with channel(pc) as ws:
        ws.send_text(key)
        assert ws.receive_json()["reason"] == "local_minute_limit"


def test_revoked_voice_ticket(pc, enrolled_voice):
    key = ticket(pc, **enrolled_voice)
    pc.post("integrations/offline").raise_for_status()
    with channel(pc) as ws:
        ws.send_text(key)
        assert ws.receive_json()["reason"] == "verification_required"


@pytest.mark.parametrize("valid", [True, False])
def test_sdk_stream_payload(pc, enrolled_voice, monkeypatch, valid):
    import asyncio
    import json
    from contextlib import asynccontextmanager

    from google.genai import live
    from test_integrations import KEY

    sent = []

    @asynccontextmanager
    async def connect(uri, additional_headers, **kw):
        assert (
            uri
            == "wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
        )
        assert additional_headers["x-goog-api-key"] == KEY

        class Transport:
            first = True

            async def send(self, text):
                assert KEY not in text
                sent.append(json.loads(text))

            async def recv(self, **kw):
                if self.first:
                    self.first = False
                    return b'{"setupComplete":{"sessionId":"fixture"}}' if valid else b"{}"
                await asyncio.Event().wait()

            async def close(self):
                pass

        yield Transport()

    monkeypatch.setattr(live, "ws_connect", connect)
    key = ticket(pc, **enrolled_voice)
    with channel(pc) as ws:
        ws.send_text(key)
        if valid:
            assert ws.receive_json()["type"] == "ready"
            ws.send_text("start")
            assert ws.receive_json()["type"] == "listening"
            ws.send_bytes(bytes(6400))
            ws.send_text("end")
            ws.send_text("stop")
            assert ws.receive()["type"] == "websocket.close"
            assert sent[2]["realtime_input"]["audio"]["mime_type"] == "audio/pcm;rate=16000"
        else:
            assert ws.receive_json()["reason"] == "invalid_handshake"
    setup = sent[0]["setup"]
    assert setup["model"] == "models/" + enrolled_voice["model"]
    assert "tools" not in setup and "inputAudioTranscription" in setup


def test_live_proxy_fails_closed(pc, enrolled_voice, monkeypatch):
    from jarvis import stream_voice

    monkeypatch.setattr(stream_voice, "getproxies", lambda: {"all": "socks5://127.0.0.1:9"})
    assert pc.post("voice/ticket", json=enrolled_voice).status_code == 409
    assert (
        pc.post("voice/ticket", json={**enrolled_voice, "free_confirmed": "true"}).status_code
        == 422
    )
