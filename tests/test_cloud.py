import time

from jarvis import cloud, gemini_probe
from jarvis.db import connect


def test_preview_send(owner, monkeypatch):
    model = next(iter(gemini_probe.REVIEWED_MODELS))
    monkeypatch.setenv("GEMINI_API_KEY", "synthetic")
    monkeypatch.setenv("GEMINI_MODEL", model)
    monkeypatch.setenv("JARVIS_CLOUD_CHAT", "1")
    monkeypatch.setenv("GEMINI_PROBE_TPM", "2048")
    monkeypatch.setenv("GEMINI_PROBE_RPM", "1")
    calls = []

    def fake(model, prompt, credential):
        calls.append(prompt)
        return "Remind me in 5 minutes to read [1]", 90

    monkeypatch.setattr(cloud, "generate", fake)
    data = {
        "text": "How?",
        "attachments": ["Manual"],
        "records": [
            owner.post("cortex", json={"subject": "Study", "value": "Review daily"}).json()["id"]
        ],
    }
    assert not owner.post("cloud/preview", json=data).json()["nonce"]
    with connect() as db:
        db.execute(
            "INSERT INTO free_probe VALUES(?,?,?)",
            (model, gemini_probe.binding(model), time.time()),
        )
    preview = owner.post("cloud/preview", json=data).json()
    assert "Review daily" in preview["prompt"] and not calls
    approved = {**data, "nonce": preview["nonce"]}
    assert owner.post("cloud/send", json={**approved, "attachments": []}).status_code == 409
    assert owner.post("cloud/send", json=approved).is_success
    assert owner.post("cloud/send", json=approved).status_code == 409
    approved["nonce"] = owner.post("cloud/preview", json=data).json()["nonce"]
    assert owner.post("cloud/send", json=approved).status_code == 429
    assert calls == [preview["prompt"]]
    assert not owner.get("tasks").json()
    assert owner.post("conversations", json={"content": "help"}).is_success
    assert owner.post("cloud/preview", json={"text": "api_key=example"}).status_code == 422
    response = next(m for m in owner.get("conversations").json() if m["sources"])
    assert "Review daily" not in response["content"]
    path = "cloud/sources/" + response["id"]
    cited = owner.post(path).json()
    assert cited["edges"][0]["dst"] == data["records"][0]
    assert cited["origin"] == response["id"]
    assert (
        owner.post(
            "links", json={"relation": "provided", "src": response["id"], "dst": data["records"][0]}
        ).status_code
        == 422
    )
    owner.patch("cortex/" + data["records"][0], json={"archived": True}).raise_for_status()
    assert not owner.post(path).json()["citations"]
