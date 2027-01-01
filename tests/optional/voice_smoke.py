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
