import os

import pytest
from jarvis import desktop


def test_instance_lock_and_shortcuts(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DB", str(tmp_path / "data.sqlite"))
    for var in ["XDG_CONFIG_HOME", "XDG_DATA_HOME", "APPDATA"]:
        monkeypatch.setenv(var, str(tmp_path))
    with desktop.exclusive("worker"), pytest.raises(SystemExit), desktop.exclusive("worker"):
        pass
    with desktop.exclusive("worker"):
        pass
    shortcut = desktop.shortcut("install")
    assert shortcut.exists()
    path = desktop.shortcut("enable")
    assert path.exists()
    desktop.shortcut("disable")
    assert not path.exists()
    path.write_text("other")
    with pytest.raises(SystemExit):
        desktop.shortcut("disable")
    assert path.read_text() == "other"
    assert desktop.proof(os.urandom(32), "one") != desktop.proof(os.urandom(32), "two")


def test_trusted_reconnect_and_foreign_instance(tmp_path, monkeypatch):
    import secrets
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).parents[1]
    (tmp_path / "apps/web/dist").mkdir(parents=True)
    (tmp_path / "apps/web/dist/index.html").touch()
    monkeypatch.setenv("JARVIS_DB", str(tmp_path / "db.sqlite"))
    monkeypatch.setenv("JARVIS_PORT", "0")
    env = dict(
        os.environ,
        PYTHONPATH=str(root / "apps/api"),
        JARVIS_PASSWORD=secrets.token_urlsafe(20),
        JARVIS_PASSWORD_HASH="",
    )
    with subprocess.Popen(
        [sys.executable, "-m", "jarvis.local"],
        cwd=tmp_path,
        env=env,
        stdout=subprocess.PIPE,
        text=True,
    ) as process:
        try:
            assert process.stdout
            port = int(process.stdout.readline().split(":")[-1].split()[0])
            for _ in range(50):
                try:
                    if desktop.connected(port):
                        break
                except (TimeoutError, ConnectionRefusedError):
                    pass
                desktop.time.sleep(0.1)
            desktop.ensure(port)
            import httpx2

            with httpx2.Client(
                base_url=f"http://127.0.0.1:{port}/api/v1/", trust_env=False
            ) as client:
                assert client.post("desktop/shutdown").status_code == 401
                client.post(
                    "auth/login", json={"password": env["JARVIS_PASSWORD"]}
                ).raise_for_status()
                assert client.post("desktop/shutdown").status_code == 403
                client.headers["X-Jarvis-Request"] = "1"
                assert client.post("desktop/unknown").status_code == 409

            monkeypatch.setenv("JARVIS_DB", str(tmp_path / "other.sqlite"))
            with pytest.raises(SystemExit, match="unverified"):
                desktop.connected(port)
            with httpx2.Client(
                base_url=f"http://127.0.0.1:{port}/api/v1/", trust_env=False
            ) as client:
                client.post(
                    "auth/login", json={"password": env["JARVIS_PASSWORD"]}
                ).raise_for_status()
                assert client.post("desktop/shutdown", headers={"X-Jarvis-Request": "1"}).is_success
            assert process.wait(10) == 0
        finally:
            process.terminate()
