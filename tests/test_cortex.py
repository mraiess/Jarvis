from jarvis.db import migrate


def test_graph(owner):
    a = {"subject": "Invoice", "value": "March", "project": "Atlas", "source": "Summary"}
    b = {"subject": "Review", "value": "Friday", "project": "Atlas", "kind": "decision"}
    x, y = [owner.post("cortex", json=p).json()["id"] for p in (a, b)]
    assert owner.post("cortex", json=a).json() == {"id": x, "duplicate": True}
    assert owner.post("links", json={"src": x, "dst": x, "relation": "about"}).status_code == 422
    owner.post("links", json={"src": x, "dst": y, "relation": "about"}).raise_for_status()
    migrate()
    query = {"query": "facture"}
    assert not owner.post("recall", json=query).json()["citations"]
    query["project"] = "Atlas"
    r = owner.post("recall", json=query).json()
    assert r["direct"] == [x] and len(r["edges"]) == 1
    assert {c["id"] for c in r["citations"]} == {x, y}
    a["value"] = "June"
    review = owner.post("cortex", json=a).json()["review"]
    assert review["source"] == "Summary"
    a.update(choice="replace", version=review["updated"], replace_id=x)
    assert owner.post("cortex", json=a).json()["id"] == x
    assert owner.put("cortex/" + x, json=a).status_code == 409
    owner.patch("cortex/" + x, json={"archived": True}).raise_for_status()
    assert not owner.post("recall", json=query).json()["citations"]
    owner.delete("memory/" + x).raise_for_status()
    approval = owner.get("approvals").json()[0]
    owner.post(
        "approvals/" + approval["id"] + "/approve", json={"digest": approval["digest"]}
    ).raise_for_status()
    g = owner.get("cortex").json()
    assert [n["id"] for n in g["nodes"]] == [y] and not g["edges"]


def test_suggestions(owner):
    for value in ["May", "June"]:
        owner.post(
            "cortex", json={"subject": "Deadline", "value": value, "choice": "keep"}
        ).raise_for_status()
    assert owner.post("consolidate").json()["suggested"] == 1
    assert owner.post("consolidate").json()["suggested"] == 0
    r = owner.post("recall", json={"query": "June"}).json()
    assert len(r["citations"]) == 1 and not r["edges"]
    assert owner.get("cortex").json()["edges"][0]["relation"] == "conflict"
    owner.patch(
        "memory/" + r["direct"][0], json={"subject": "Other", "value": "June"}
    ).raise_for_status()
    assert not owner.get("cortex").json()["edges"]


def test_thread(owner):
    key = owner.post("threads", json={"name": "New", "project": "Atlas"}).json()["id"]
    old = owner.get("threads/" + key).json()["digest"]
    owner.post("conversations", json={"thread": key, "content": "List tasks"}).raise_for_status()
    assert len(owner.get("conversations?thread=" + key).json()) == 2
    assert not owner.get("conversations").json()
    assert [n["project"] for n in owner.get("cortex").json()["nodes"]] == ["Atlas"] * 2
    for digest, status in [(old, 409), (owner.get("threads/" + key).json()["digest"], 200)]:
        assert (
            owner.request("DELETE", "threads/" + key, json={"digest": digest}).status_code == status
        )
    assert not owner.get("cortex").json()["nodes"]


def test_handoff_scope_and_task_links(owner):
    thread = owner.post("threads", json={"name": "Studio", "project": "Atelier"}).json()["id"]
    owner.post(
        "memory", json={"subject": "Location", "value": "Workshop", "thread": thread}
    ).raise_for_status()
    assert owner.get("memory").json()[0]["project"] == "Atelier"
    task = owner.post(
        "capture", json={"title": "Workshop", "due": 2000000000, "request_id": "a" * 32}
    ).json()["id"]
    record = {
        "kind": "handoff",
        "project": "Atelier",
        "subject": "Session",
        "value": "Ready",
        "tasks": [task],
    }
    handoff = owner.post("cortex", json=record).json()["id"]
    query = {"query": "Where was I?", "project": "Atelier"}
    result = owner.post("recall", json=query).json()
    assert result["direct"] == [handoff] and result["edges"][0]["dst"] == task
    review = owner.post("cortex", json={**record, "value": "New"}).json()
    assert review["affected"] == ["Workshop"]
    owner.patch("cortex/" + task, json={"project": "Separate"}).raise_for_status()
    assert not owner.post("recall", json=query).json()["edges"]


def test_expiry_publishes_deletion(owner):
    import time

    from jarvis.worker import maintenance

    now = time.time()
    key = owner.post(
        "memory", json={"subject": "Session", "value": "Short", "expires": now + 20}
    ).json()["id"]
    maintenance(now + 21)
    assert not owner.get("cortex").json()["nodes"]
    assert any(
        e["type"] == "memory.deleted" and e["object_id"] == key for e in owner.get("events").json()
    )
