import time

from jarvis.worker import maintenance


def test_traversed_only(owner):
    a, b, c = [
        owner.post("cortex", json={"subject": s, "value": "Local record"}).json()["id"]
        for s in ("Alpha", "Beta", "Gamma")
    ]
    edge = {"src": a, "dst": b, "relation": "about"}
    owner.post("links", json=edge).raise_for_status()
    owner.post("links", json={**edge, "src": b, "dst": c}).raise_for_status()
    r = owner.post("recall", json={"query": "Alpha", "semantic": False}).json()
    path = "events?after=" + str(r["event_id"] - 1)
    trace = owner.get(path).json()[0]["trace"]
    assert [x["src"] for x in trace] == [a, b, a] and trace[-1]["dst"] == b
    assert "Alpha" not in str(trace)
    owner.post("links", json={**edge, "remove": True}).raise_for_status()
    assert len(owner.get(path).json()[0]["trace"]) == 2
    owner.patch("memory/" + b, json={"subject": "Changed", "value": "New"}).raise_for_status()
    assert len(owner.get(path).json()[0]["trace"]) == 1
    owner.post("lock").raise_for_status()
    assert owner.get(path).status_code == 423


def test_expired_trace(owner):
    now = time.time()
    key = owner.post(
        "memory", json={"subject": "Alpha", "value": "Old", "expires": now + 10}
    ).json()["id"]
    owner.post("cloud/preview", json={"text": "Why", "records": [key]}).raise_for_status()
    assert owner.get("events").json()[-1]["trace"][0]["src"] == key
    maintenance(now + 20)
    assert all("trace" not in e for e in owner.get("events").json())
