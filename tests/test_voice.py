"""Synthetic voice updates. No Telegram, microphone, audio playback or recordings."""

import json
import time

import httpx2
import pytest
from jarvis import voice
from jarvis.core import create_task, set_paused
from jarvis.db import connect, migrate
from jarvis.telegram import Config, poll_once


@pytest.fixture
def bot(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DB", str(tmp_path / "test.sqlite"))
    migrate()
    return Config(101, "12345:" + ("x" * 32), voice_queries=True)


def message(size):
    return {
        "update_id": 11,
        "message": {
            "date": int(time.time()),
            "from": {"id": 101, "is_bot": False},
            "chat": {"id": 101, "type": "private"},
            "voice": {
                "file_id": "synthetic_file",
                "file_unique_id": "synthetic_unique",
                "duration": 1,
                "file_size": size,
                "mime_type": "audio/ogg",
            },
        },
    }


def run(bot, update, media=b"", fault=None):
    calls = []
    replies = []

    def transport(request):
        assert request.url.host == "api.telegram.org"
        op = request.url.path.split("/")[-1]
        calls.append(op)
        if op == "getUpdates":
            result = [update, update]
        elif op == "getFile":
            assert json.loads(request.content) == {"file_id": "synthetic_file"}
            result = {
                "file_unique_id": "synthetic_unique",
                "file_size": update["message"]["voice"]["file_size"],
                "file_path": "voice/file_123.oga",
            }
            if fault == "path":
                result["file_path"] = "voice/../secrets.oga"
            if fault == "url":
                result["file_path"] = "https://other.invalid/a"
            if fault == "identity":
                result["file_unique_id"] = "another_file"
            if fault == "paused":
                with connect() as db:
                    set_paused(db, True)
            if fault == "missing":
                return httpx2.Response(404, json={"ok": False})
        elif op == "file_123.oga":
            assert request.method == "GET"
            if fault == "timeout":
                raise httpx2.ReadTimeout("fixture")
            if fault == "redirect":
                return httpx2.Response(302, headers={"Location": "https://other.invalid/"})
            return httpx2.Response(200, stream=httpx2.ByteStream(media))
        else:
            assert op == "sendMessage"
            sent = json.loads(request.content)
            assert sent["chat_id"] == 101
            replies.append(sent["text"])
            result = {"message_id": 12, "chat": {"type": "private", "id": 101}}
        return httpx2.Response(200, json={"ok": True, "result": result})

    with httpx2.Client(transport=httpx2.MockTransport(transport)) as client:
        poll_once(client, bot)
        migrate()
        poll_once(client, bot)
    with connect() as db:
        dump = str(list(db.iterdump()))
        assert "synthetic_file" not in dump and "synthetic_unique" not in dump
        assert not db.execute("SELECT 1 FROM messages").fetchone()
    assert calls.count("getUpdates") == 2
    return calls, replies


@pytest.mark.parametrize(
    "case",
    [
        "disabled",
        "other",
        "group",
        "forward",
        "stale",
        "paused",
        "text",
        "caption",
        "bad_type",
        "huge",
        "long",
        "bad_id",
        "invalid_duration",
    ],
)
def test_filter_before_download(bot, case):
    from dataclasses import replace

    update = message(123)
    msg = update["message"]
    if case == "disabled":
        bot = replace(bot, voice_queries=False)
    if case == "other":
        msg["from"]["id"] = 102
    if case == "group":
        msg["chat"]["type"] = "group"
    if case == "forward":
        msg["forward_origin"] = {}
    if case == "stale":
        msg["date"] -= 360
    if case == "paused":
        with connect() as db:
            set_paused(db, True)
    if case in {"text", "caption"}:
        msg[case] = "/resume"
    if case == "bad_type":
        msg["voice"]["mime_type"] = []
    if case == "huge":
        msg["voice"]["file_size"] = voice.MAX_BYTES + 1
    if case == "long":
        msg["voice"]["duration"] = voice.MAX_SECONDS + 1
    if case == "invalid_duration":
        msg["voice"]["duration"] = True
    if case == "bad_id":
        msg["voice"]["file_id"] = "../../x"
    assert run(bot, update) == (["getUpdates", "getUpdates"], [])


@pytest.mark.parametrize(
    "fault",
    [
        "path",
        "url",
        "identity",
        "paused",
        "missing",
        "timeout",
        "redirect",
        "oversize",
        "truncated",
        "invalid",
    ],
)
def test_invalid_media_and_failures(bot, fault):
    data = b"invalid"
    size = len(data) + {"oversize": -1, "truncated": 1}.get(fault, 0)
    calls, replies = run(bot, message(size), data, fault)
    assert calls.count("getFile") == 1
    assert calls.count("file_123.oga") == int(
        fault in {"timeout", "redirect", "oversize", "truncated", "invalid"}
    )
    assert replies == [voice.STOPPED if fault == "paused" else voice.UNAVAILABLE]


def test_no_action_from_recognizer(bot, monkeypatch):
    monkeypatch.setattr(voice, "normalize", lambda data, seconds: b"")
    monkeypatch.setattr(voice, "recognize", lambda pcm: "Remind me in 5 minutes to test")
    assert run(bot, message(1), b"x")[1] == [voice.UNAVAILABLE]
    with connect() as db:
        assert not db.execute("SELECT 1 FROM tasks").fetchone()


def exercise_speech(bot, audio, expected):
    create_task("Private title", time.time() + 100, "UTC")
    calls, replies = run(bot, message(len(audio)), audio)
    assert calls.count("file_123.oga") == 1
    assert len(replies) == 1 and expected in replies[0]
    assert "Private title" not in replies[0]
    with connect() as db:
        assert db.execute("SELECT count(*) FROM tasks").fetchone()[0] == 1
        assert db.execute("SELECT voice_queries FROM bot_status").fetchone()[0] == 1
