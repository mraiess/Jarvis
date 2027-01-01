"""Synthetic Bot API transport. No bot credentials, network or human messages."""

import json
import time

import httpx2
import pytest
from jarvis.db import connect, migrate, paused
from jarvis.telegram import BotUnavailable, Config, accept, cursor, poll_once


@pytest.fixture
def config(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DB", str(tmp_path / "test.sqlite"))
    migrate()
    return Config(101, "12345:" + ("x" * 32))


def message(i=1, text="Remind me in 5 minutes to check progress"):
    return {
        "update_id": i,
        "message": {
            "from": {"id": 101, "is_bot": False},
            "chat": {"id": 101, "type": "private"},
            "date": int(time.time()),
            "text": text,
        },
    }


@pytest.mark.parametrize(
    "change",
    [
        {"from": {"id": 102, "is_bot": False}},
        {"from": {"id": 101, "is_bot": True}},
        {"chat": {"id": 102, "type": "private"}},
        {"chat": {"id": 101, "type": "group"}},
        {"date": 1},
        {"date": False},
        {"via_bot": {}},
        {"forward_origin": {}},
        {"sender_chat": {}},
        {"text": None},
        {"from": None},
    ],
)
def test_owner_filter(config, change):
    update = message()
    update["message"].update(change)
    assert accept(update, config) is None
    assert accept({"update_id": 2, "callback_query": {"data": "yes"}}, config) is None
    assert cursor(config) == 3
    with connect() as db:
        for table in ("messages", "tasks", "events"):
            assert not db.execute(f"SELECT 1 FROM {table}").fetchone()


def test_poll_replay_and_confirm(config):
    requests = []

    def transport(request):
        params = json.loads(request.content)
        requests.append(params)
        if request.url.path.endswith("/getUpdates"):
            result = [message(), message(), {"update_id": 2, "edited_message": {}}]
        else:
            assert request.url.path.endswith("/sendMessage")
            assert params["chat_id"] == 101 and "parse_mode" not in params
            assert params["link_preview_options"]["is_disabled"]
            assert "Reminder created" in params["text"]
            result = {"message_id": 22, "chat": {"id": 101, "type": "private"}}
        return httpx2.Response(200, json={"ok": True, "result": result})

    with httpx2.Client(transport=httpx2.MockTransport(transport)) as client:
        poll_once(client, config)
        migrate()
        poll_once(client, Config(101, "12345:" + ("y" * 32)))
    assert len(requests) == 3 and "offset" not in requests[0] and requests[-1]["offset"] == 3
    with connect() as db:
        assert db.execute("SELECT count(*) FROM tasks").fetchone()[0] == 1
        assert (
            db.execute("SELECT status FROM bot_updates WHERE update_id=1").fetchone()[0]
            == "confirmed"
        )


@pytest.mark.parametrize("mode", ["timeout", "wrong_chat", "server_error"])
def test_uncertain_reply_no_automatic_resend(config, mode):
    calls = []

    def transport(request):
        if request.url.path.endswith("/getUpdates"):
            return httpx2.Response(200, json={"ok": True, "result": [message()]})
        calls.append(1)
        if mode == "timeout":
            raise httpx2.ReadTimeout("fixture")
        if mode == "server_error":
            return httpx2.Response(503, json={"ok": False})
        return httpx2.Response(
            200,
            json={"ok": True, "result": {"message_id": 2, "chat": {"id": 303, "type": "private"}}},
        )

    with httpx2.Client(transport=httpx2.MockTransport(transport)) as client:
        with pytest.raises(BotUnavailable):
            poll_once(client, config)
        poll_once(client, config)
    assert calls == [1]
    with connect() as db:
        assert db.execute("SELECT status FROM bot_updates").fetchone()[0] == "unknown"
        assert db.execute("SELECT count(*) FROM tasks").fetchone()[0] == 1


def test_controls_and_secret_handling(config):
    assert config.token not in repr(config)
    assert "Sensitive" in accept(message(1, "password=synthetic"), config)
    assert "paused" in accept(message(2, "/pause"), config)
    assert paused() and "paused" in accept(message(3), config)
    assert "resumed" in accept(message(4, "/resume"), config)
    assert "Reminder created" in accept(message(5), config)
    with connect() as db:
        key = db.execute("SELECT id FROM tasks").fetchone()[0]
        assert db.execute("SELECT count(*) FROM messages").fetchone()[0] == 2
    assert key in accept(message(6, "/tasks"), config)
    assert accept(message(7, "/cancel " + key), config) == "Cancelled."
    assert accept(message(8, "/tasks"), config) == "No pending reminders."
