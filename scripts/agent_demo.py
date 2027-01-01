"""Run the local approval and delivery path with synthetic files and a fresh worker."""

import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from hashlib import sha256
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
GOAL = "Inspect this authorized demo project, identify its problems, and produce a prioritized Markdown report."


def main():
    folder = Path(tempfile.mkdtemp(prefix="jarvis-demo-")).resolve()
    src = shutil.copytree(ROOT / "examples/Studio", folder / "Studio", symlinks=True)
    (src / "studio.json").write_text("{")
    out = folder / "Reports"
    out.mkdir()
    os.chdir(folder)
    for name in list(os.environ):
        if name.startswith("JARVIS_"):
            del os.environ[name]
    password = secrets.token_urlsafe(24)
    os.environ.update(
        PYTHONPATH=str(ROOT / "apps/api"),
        JARVIS_DB=str(folder / "demo.sqlite"),
        JARVIS_KEY_DIR=str(folder / "keys"),
        JARVIS_PASSWORD=password,
        JARVIS_AGENT_PROJECTS=str(src),
        JARVIS_AGENT_OUTPUTS=str(out),
    )
    sys.path.insert(0, str(ROOT / "apps/api"))
    from jarvis import api, missions

    with TestClient(api.app, base_url="http://testserver/api/v1/") as client:
        client.headers["X-Jarvis-Request"] = "1"
        client.post("auth/login", json={"password": password}).raise_for_status()
        job = (
            client.post("agent", json={"project": str(src), "output": str(out), "goal": GOAL})
            .raise_for_status()
            .json()
        )
        url = "missions/" + job["id"]
        print(GOAL, flush=True)
        client.post(
            url,
            json={
                "action": "approve",
                "version": job["version"],
                "approval": job["agent"]["approval"],
            },
        ).raise_for_status()
        # Checkpoint in this process, resume from SQLite in a different process.
        token = missions.claim()
        if not token:
            raise RuntimeError("No planning job")
        missions.run(token)
        with subprocess.Popen([sys.executable, "-m", "jarvis.worker"]) as worker:
            try:
                until = time.monotonic() + 45
                last = None
                while time.monotonic() < until and worker.poll() is None:
                    job = client.get(url).raise_for_status().json()
                    if job["percent"] != last:
                        last = job["percent"]
                        print(
                            f"{last}% verified",
                            *(s["tool"] for s in job["steps"] if s["state"] == "verified"),
                            flush=True,
                        )
                    if job["state"] != "running":
                        break
                    time.sleep(0.25)
            finally:
                worker.terminate()
        if job["state"] != "complete":
            raise RuntimeError(job["agent"]["reason"] or "Worker stopped or timed out")
        receipt = job["agent"]["receipt"]
        path = out / receipt["name"]
        body = path.read_bytes()
        if sha256(body).hexdigest() != receipt["digest"] or b"studio.json:1" not in body:
            raise RuntimeError("Missing or invalid output")
        print(body.decode())
        print(f"Verified report at {path}")


if __name__ == "__main__":
    main()
