"""Exercise a throwaway, loopback-only Compose project and remove just its resources."""

import http.cookiejar
import json
import os
import secrets
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

from jarvis.setup import initialize


def wait_for(test, what: str) -> None:
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        if test():
            return
        time.sleep(0.25)
    raise TimeoutError(what)


def main() -> None:
    project = "jarvis-smoke-" + secrets.token_hex(8)
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "test.env"
        password = secrets.token_urlsafe(30)
        initialize(file, password, password)
        env = dict(os.environ, JARVIS_PORT="0")
        for key in ("JARVIS_PASSWORD", "JARVIS_PASSWORD_HASH", "COMPOSE_FILE"):
            env.pop(key, None)
        command = [
            "docker",
            "compose",
            "-f",
            "compose.yaml",
            "--env-file",
            str(file),
            "-p",
            project,
        ]

        def compose(*args: str) -> None:
            subprocess.run([*command, *args], check=True, env=env)

        try:
            compose("up", "--build", "--wait", "--wait-timeout", "60")
            address = subprocess.check_output(
                [*command, "port", "api", "8000"], env=env, text=True
            ).strip()
            if not address.startswith("127.0.0.1:"):
                raise RuntimeError("Expected a private loopback port")
            url = "http://" + address
            client = urllib.request.build_opener(
                urllib.request.ProxyHandler({}),
                urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
            )
            assert b"Jarvis" in client.open(url, timeout=5).read()

            def ask(path: str, data: dict | None = None):
                request = urllib.request.Request(
                    url + "/api/v1/" + path,
                    json.dumps(data).encode() if data else None,
                    {"Content-Type": "application/json", "X-Jarvis-Request": "1", "Origin": url},
                )
                with client.open(request, timeout=5) as response:
                    return json.load(response)

            assert ask("auth/login", {"password": password})["owner"] == "Owner"
            wait_for(lambda: ask("system")["worker_online"], "Missing worker signal")
            compose("stop", "worker")
            ask(
                "tasks",
                {
                    "title": "Synthetic check",
                    "due": "2024-02-01T10:00:00",
                    "timezone": "Africa/Casablanca",
                },
            )
            assert ask("tasks")[0]["status"] == "pending"
            compose("start", "worker")
            wait_for(lambda: ask("tasks")[0]["status"] == "completed", "Missing local delivery")
            seen = ask("system")["last_seen"]
            compose("restart", "worker")
            wait_for(lambda: ask("system")["last_seen"] > seen, "No new heartbeat after restart")
            assert len([e for e in ask("events") if e["type"] == "job.delivered"]) == 1
            print("Passed Compose login, timezone, worker restart and one local delivery.")
        finally:
            compose("down", "--volumes", "--rmi", "local")


if __name__ == "__main__":
    main()
