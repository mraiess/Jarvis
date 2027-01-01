import time

import pytest
from jarvis import agent_files as fs
from jarvis.core import uid


@pytest.fixture
def roots(tmp_path, monkeypatch):
    project = tmp_path / "demo"
    project.mkdir()
    output = tmp_path / "reports"
    output.mkdir()
    monkeypatch.setenv("JARVIS_AGENT_PROJECTS", str(project))
    monkeypatch.setenv("JARVIS_AGENT_OUTPUTS", str(output))
    return project, output


def test_scope(roots, monkeypatch):
    src, dst = roots
    (src / "README.md").write_text("One")
    (src / ".env").write_text("private")
    (src / "notes.txt").write_text("password: fixture")
    p = fs.grant("projects", str(src))
    assert fs.scan(p, time.monotonic() + 1) == ({"README.md": "One"}, 1)
    with pytest.raises(TimeoutError):
        fs.scan(p, 0)
    for path in (dst, src / "..", src.parent):
        with pytest.raises(fs.Blocked):
            fs.grant("projects", str(path))
    with pytest.raises(fs.Blocked):
        fs.read(None, "../README.md")
    monkeypatch.delenv("JARVIS_AGENT_PROJECTS")
    with pytest.raises(fs.Blocked):
        fs.scan(p, time.monotonic() + 1)


def test_links(roots):
    src, dst = roots
    outside = dst / "private.txt"
    outside.write_text("private")
    (src / "link.txt").symlink_to(outside)
    p = fs.grant("projects", str(src))
    with pytest.raises(fs.Blocked):
        fs.scan(p, time.monotonic() + 1)
    (src / "link.txt").unlink()
    (src / "copy.md").hardlink_to(outside)
    with pytest.raises(fs.Blocked):
        fs.scan(p, time.monotonic() + 1)


def test_publish(roots):
    _, dst = roots
    out = fs.grant("outputs", str(dst))
    key = uid()
    result = fs.publish(out, key, "one")
    with pytest.raises(fs.Blocked):
        fs.publish(out, key, "one")
    assert fs.publish(out, key, "one", recover=True) == result
    with pytest.raises(fs.Blocked):
        fs.publish(out, key, "two", recover=True)
    assert (dst / fs.report_name(key)).read_text() == "one"
    dst.rename(dst.parent / "old")
    dst.mkdir()
    with pytest.raises(fs.Blocked):
        fs.publish(out, uid(), "two")


def test_recover_never_recreates(roots):
    _, dst = roots
    folder = fs.grant("outputs", str(dst))
    with pytest.raises(fs.Blocked, match="output_mismatch"):
        fs.publish(folder, uid(), "report", recover=True)
    assert not list(dst.iterdir())
