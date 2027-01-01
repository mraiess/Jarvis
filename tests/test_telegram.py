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


@pytest.fixture
def opt_in(config, monkeypatch):
    from dataclasses import replace
    from datetime import UTC, datetime

    clock = [datetime(2031, 1, 1, 20, 0, tzinfo=UTC).timestamp()]
    monkeypatch.setattr("jarvis.telegram.time.time", lambda: clock[0])
    return replace(config, reminders=True, timezone="UTC"), clock


@pytest.mark.parametrize("action", [0, 1, 2])
def test_notification_quiet_hours_restart_and_replay(opt_in, config, action):
    from dataclasses import replace

    from jarvis.core import tick
    from jarvis.telegram import deliver_one

    bot, clock = opt_in
    command = message(1, "/notify 2031-01-01T23:30 Review")
    assert "disabled" in accept(command, config)
    approve_notification(bot, message(2, command["message"]["text"]))
    calls = []

    def transport(request):
        params = json.loads(request.content)
        calls.append(params)
        assert params["chat_id"] == bot.owner
        assert params["text"] == "Reminder · Review"
        return httpx2.Response(
            200,
            json={"ok": True, "result": {"message_id": 60, "chat": {"id": 101, "type": "private"}}},
        )

    with httpx2.Client(transport=httpx2.MockTransport(transport)) as client:
        clock[0] += 4 * 3600
        assert tick()
        assert not deliver_one(client, bot)
        clock[0] += 7 * 3600
        migrate()
        assert not deliver_one(client, config)
        assert not deliver_one(client, replace(bot, owner=800))
        assert deliver_one(client, bot)
        migrate()
        assert not deliver_one(client, bot)
    assert len(calls) == 1
    with connect() as db:
        assert tuple(db.execute("SELECT status,message_id FROM bot_notifications").fetchone()) == (
            "confirmed",
            60,
        )

    if action == 2:
        clock[0] += 86401
    reply = callback(calls[0], min(action, 1), 77)
    assert "No change" in accept(reply, bot).text
    reply["callback_query"]["message"]["message_id"] = 60
    reply["update_id"] = 78
    assert ["Done", "Snoozed", "No change"][action] in accept(reply, bot).text
    reply["update_id"] = 79
    assert "No change" in accept(reply, bot).text
    with connect() as db:
        alert = db.execute("SELECT * FROM alerts").fetchone()
        assert alert["state"] == ("done" if action == 0 else "open")
        if action == 1:
            assert alert["available"] == clock[0] + 1200


@pytest.mark.parametrize("change", ["cancel", "stop", "edit", "expire", "failure"])
def test_no_unapproved_notification(opt_in, change):
    from jarvis.core import cancel_task, set_paused, tick
    from jarvis.telegram import deliver_one
    from jarvis.worker import maintenance

    bot, clock = opt_in
    approve_notification(bot, message(1, "/notify 2031-01-01T20:01 Review"))
    with connect() as db:
        key = db.execute("SELECT id FROM tasks").fetchone()[0]
        if change == "cancel":
            assert cancel_task(db, key)
        if change == "stop":
            set_paused(db, True)
            set_paused(db, False)
        if change == "edit":
            db.execute("UPDATE tasks SET title='changed'")
    clock[0] += 120
    tick()
    if change == "expire":
        clock[0] += 86400
        maintenance(clock[0])
    attempts = []

    def transport(request):
        attempts.append(1)
        raise httpx2.ReadTimeout("fixture")

    with httpx2.Client(transport=httpx2.MockTransport(transport)) as client:
        if change == "failure":
            with pytest.raises(BotUnavailable):
                deliver_one(client, bot)
            migrate()
        assert not deliver_one(client, bot)
    assert len(attempts) == int(change == "failure")
    with connect() as db:
        expected = {"failure": "unknown", "expire": "expired"}.get(change, "revoked")
        assert db.execute("SELECT status FROM bot_notifications").fetchone()[0] == expected


def test_cancel_deferred_notification_preserves_local_delivery(opt_in):
    from jarvis.core import tick
    from jarvis.telegram import deliver_one

    bot, clock = opt_in
    reply = approve_notification(bot, message(1, "/notify 2031-01-01T23:30 Review"))
    key = reply.split("/cancel ")[1]
    clock[0] += 4 * 3600
    assert tick()
    migrate()
    assert key in accept(message(2, "/tasks"), bot)
    assert "revoked" in accept(message(3, "/cancel " + key), bot)
    assert "No matching" in accept(message(4, "/cancel " + key), bot)
    assert key not in accept(message(5, "/tasks"), bot)
    clock[0] += 8 * 3600
    with httpx2.Client(transport=httpx2.MockTransport(lambda request: pytest.fail())) as client:
        assert not deliver_one(client, bot)
    with connect() as db:
        assert db.execute("SELECT status FROM tasks").fetchone()[0] == "completed"
        assert db.execute("SELECT count(*) FROM deliveries").fetchone()[0] == 1
        assert db.execute("SELECT status FROM bot_notifications").fetchone()[0] == "revoked"
        assert (
            db.execute("SELECT count(*) FROM events WHERE type='telegram.revoked'").fetchone()[0]
            == 1
        )


def preview_notification(bot, request_update):
    sent = []

    def transport(request):
        params = json.loads(request.content)
        if request.url.path.endswith("/getUpdates"):
            assert "callback_query" in params["allowed_updates"]
            result = [request_update]
        else:
            assert request.url.path.endswith("/sendMessage")
            assert params["chat_id"] == bot.owner
            sent.append(params)
            result = {"message_id": 43, "chat": {"id": bot.owner, "type": "private"}}
        return httpx2.Response(200, json={"ok": True, "result": result})

    with httpx2.Client(transport=httpx2.MockTransport(transport)) as client:
        poll_once(client, bot)
    assert len(sent) == 1
    preview = sent[0]
    buttons = preview["reply_markup"]["inline_keyboard"][0]
    assert [b["text"] for b in buttons] == ["Send once", "Keep local"]
    assert all(len(b["callback_data"].encode()) <= 64 for b in buttons)
    with connect() as db:
        assert db.execute("SELECT status FROM bot_notifications").fetchone()[0] == "review"
        persisted = str(list(db.iterdump()))
        assert all(b["callback_data"] not in persisted for b in buttons)
    return preview


def callback(preview, index=0, update_id=20):
    return {
        "update_id": update_id,
        "callback_query": {
            "id": "synthetic-query",
            "from": {"id": 101, "is_bot": False},
            "data": preview["reply_markup"]["inline_keyboard"][0][index]["callback_data"],
            "message": {
                "message_id": 43,
                "text": preview["text"],
                "chat": {"id": 101, "type": "private"},
                "from": {"id": 12345, "is_bot": True},
            },
        },
    }


def approve_notification(bot, update):
    preview = preview_notification(bot, update)
    migrate()
    answers = []

    def transport(request):
        if request.url.path.endswith("/getUpdates"):
            result = [callback(preview), callback(preview)]
        else:
            assert request.url.path.endswith("/answerCallbackQuery")
            answers.append(json.loads(request.content))
            result = True
        return httpx2.Response(200, json={"ok": True, "result": result})

    with httpx2.Client(transport=httpx2.MockTransport(transport)) as client:
        poll_once(client, bot)
    assert len(answers) == 1
    assert answers[0]["callback_query_id"] == "synthetic-query"
    assert "scheduled" in answers[0]["text"]
    assert "No change" in accept(callback(preview, 1, 21), bot).text
    with connect() as db:
        assert db.execute("SELECT status FROM bot_notifications").fetchone()[0] == "pending"
        assert not db.execute("SELECT 1 FROM bot_reviews").fetchone()
    return preview["text"]


@pytest.mark.parametrize(
    "change",
    [
        "sender",
        "bot",
        "room",
        "group",
        "message_id",
        "token",
        "preview",
        "title",
        "policy",
        "expired",
        "deny",
        "pause",
        "disabled",
        "no_confirmation",
        "wrong_bot",
        "inline",
    ],
)
def test_confirmation_cannot_authorize_other_sends(opt_in, change):
    from dataclasses import replace

    from jarvis.core import tick
    from jarvis.telegram import deliver_one
    from jarvis.worker import maintenance

    bot, clock = opt_in
    preview = preview_notification(bot, message(1, "/notify 2031-01-01T20:20 Study"))
    update = callback(preview)
    query = update["callback_query"]
    source = query["message"]
    use_bot = bot
    if change == "sender":
        query["from"]["id"] = 999
    elif change == "bot":
        query["from"]["is_bot"] = True
    elif change == "room":
        source["chat"]["id"] = 102
    elif change == "group":
        source["chat"]["type"] = "group"
    elif change == "message_id":
        source["message_id"] += 1
    elif change == "token":
        query["data"] = "Z" * 32
    elif change == "preview":
        source["text"] += " changed"
    elif change == "title":
        with connect() as db:
            db.execute("UPDATE tasks SET title='Changed'")
    elif change == "policy":
        use_bot = replace(bot, quiet_start=23)
    elif change == "expired":
        clock[0] += 300
    elif change == "deny":
        assert "Kept local" in accept(callback(preview, 1, 9), bot).text
    elif change == "pause":
        accept(message(2, "/pause"), bot)
        accept(message(3, "/resume"), bot)
    elif change == "disabled":
        use_bot = replace(bot, reminders=False)
    elif change == "wrong_bot":
        source["from"]["id"] += 1
    elif change == "inline":
        query["inline_message_id"] = "fixture"
    if change != "no_confirmation":
        result = accept(update, use_bot)
        assert result is None or "No change" in result.text
    clock[0] += 1300
    assert tick()
    with httpx2.Client(transport=httpx2.MockTransport(lambda request: pytest.fail())) as client:
        assert not deliver_one(client, bot)
    maintenance(clock[0])
    with connect() as db:
        assert not db.execute("SELECT 1 FROM bot_reviews").fetchone()
        assert db.execute("SELECT status FROM bot_notifications").fetchone()[0] in {
            "revoked",
            "expired",
        }
        assert not db.execute("SELECT 1 FROM events WHERE type='telegram.scheduled'").fetchone()


def test_upgrade_keeps_reminder_but_requires_new_dispatch_consent(tmp_path, monkeypatch):
    from jarvis.db import MIGRATIONS

    monkeypatch.setenv("JARVIS_DB", str(tmp_path / "previous.sqlite"))
    with connect() as db:
        db.executescript("".join(MIGRATIONS[:6]) + "PRAGMA user_version=6;")
        db.execute("INSERT INTO tasks VALUES('t','Test',1,'UTC','pending',NULL)")
        db.execute("INSERT INTO occurrences(id,task_id,due,status) VALUES('o','t',1,'pending')")
        db.execute("INSERT INTO bot_notifications VALUES('o','scope','old','pending',2,NULL)")
    migrate()
    migrate()
    with connect() as db:
        assert db.execute("SELECT status FROM tasks").fetchone()[0] == "pending"
        assert db.execute("SELECT status FROM bot_notifications").fetchone()[0] == "revoked"
        assert (
            db.execute("SELECT count(*) FROM events WHERE type='telegram.revoked'").fetchone()[0]
            == 1
        )


def test_brief_once_and_existing_task(opt_in):
    from jarvis.core import create_task
    from jarvis.telegram import deliver_brief
    from jarvis.telegram_review import Preview

    bot, clock = opt_in
    key = create_task("Synthetic", clock[0] + 500, "UTC")
    assert isinstance(accept(message(1, "/deliver " + key), bot), Preview)
    assert "One task" in accept(message(2, "/brief 08-10"), bot)
    calls = []

    def send(request):
        calls.append(json.loads(request.content)["text"])
        return httpx2.Response(
            200,
            json={"ok": True, "result": {"message_id": 44, "chat": {"id": 101, "type": "private"}}},
        )

    with httpx2.Client(transport=httpx2.MockTransport(send)) as client:
        assert not deliver_brief(client, bot)
        clock[0] += 12 * 3600
        assert deliver_brief(client, bot)
        assert not deliver_brief(client, bot)
        assert len(calls) == 1 and "Synthetic" not in calls[0]


def test_coordinator_has_no_transcript(opt_in, monkeypatch):
    bot, _ = opt_in
    monkeypatch.setenv("JARVIS_ROLE", "coordinator")
    assert "unavailable" in accept(message(1, "Recall city"), bot)
    assert "unavailable" in accept(message(2, "/status"), bot)
    with connect() as db:
        assert not db.execute("SELECT * FROM messages").fetchall()
