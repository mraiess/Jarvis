"""Trusted checkout launcher. Never execute a command supplied by the UI."""

import argparse
import contextlib
import hashlib
import hmac
import http.client
import json
import os
import secrets
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[3]


def service_id() -> Path:
    return (
        Path(os.environ.get("JARVIS_DB") or "jarvis.sqlite").resolve().with_suffix(".instance.key")
    )


@contextlib.contextmanager
def exclusive(name: str):
    # SQLite releases the OS lock on a crash, including on Windows.
    file = Path(os.environ.get("JARVIS_DB") or "jarvis.sqlite").resolve()
    guard = sqlite3.connect(str(file) + "." + name + ".lock", timeout=0)
    try:
        try:
            guard.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError:
            raise SystemExit(f"JARVIS {name} already runs for this database.") from None
        yield
    finally:
        guard.close()


def proof(key: bytes, nonce: str) -> str:
    return hmac.new(key, nonce.encode(), hashlib.sha256).hexdigest()


def connected(port: int) -> bool:
    nonce = secrets.token_hex(24)
    client = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
    try:
        client.request("GET", "/health/instance?nonce=" + nonce)
        response = client.getresponse()
        if response.status == 200:
            actual = json.loads(response.read(256))["proof"]
            if hmac.compare_digest(proof(service_id().read_bytes(), nonce), actual):
                return True
    except ConnectionRefusedError:
        return False
    except (KeyError, ValueError, TypeError, OSError, http.client.HTTPException):
        pass
    finally:
        client.close()
    raise SystemExit("Port is occupied by an unverified service. Check JARVIS_PORT.")


def ensure(port: int) -> None:
    with exclusive("launcher"):
        if connected(port):
            return
        if not (os.getenv("JARVIS_PASSWORD_HASH") or os.getenv("JARVIS_PASSWORD")):
            raise SystemExit("Run make init before first launch.")
        proc = subprocess.Popen(
            [sys.executable, "-m", "jarvis.local"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=os.name != "nt",
            creationflags=0x08000000 if os.name == "nt" else 0,
        )
        for _ in range(100):
            if proc.poll() is not None:
                break
            time.sleep(0.1)
            if connected(port):
                return
        raise SystemExit(
            "Could not start JARVIS. Run the server in the foreground for diagnostics."
        )


def shortcut(action: str) -> Path:
    startup = action != "install"
    if os.name == "nt":
        directory = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs"
        if startup:
            directory /= "Startup"
        path = directory / "JARVIS Desktop.cmd"
        python = ROOT / ".venv/Scripts/pythonw.exe"
        content = f'@echo off\ncd /d "{ROOT}"\nset "PYTHONPATH=apps/api"\nstart "" "{python}" -m jarvis.desktop\n'
    else:
        directory = (
            Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "autostart"
            if startup
            else Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
            / "applications"
        )
        path = directory / "jarvis-desktop.desktop"
        if any(c in str(ROOT) for c in '"%$\n`\\'):
            raise SystemExit("Unsupported character in checkout path")
        content = f'[Desktop Entry]\nType=Application\nName=JARVIS\nTerminal=false\nPath={ROOT}\nIcon={ROOT}/apps/web/src-tauri/icons/icon.png\nExec=/usr/bin/env PYTHONPATH=apps/api "{ROOT}/.venv/bin/python" -m jarvis.desktop\n'
    if path.is_symlink() or (path.exists() and (not path.is_file() or path.read_text() != content)):
        raise SystemExit("An unrelated shortcut exists. Kept unchanged.")
    if action == "status":
        return path
    if action == "disable":
        path.unlink(missing_ok=True)
    elif not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x") as stream:
            stream.write(content)
    return path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action", choices=["open", "install", "enable", "disable"], default="open", nargs="?"
    )
    action = parser.parse_args().action
    os.chdir(ROOT)
    if action != "open":
        print(shortcut(action))
        return
    load_dotenv()
    binary = (
        ROOT
        / "apps/web/src-tauri/target/release"
        / ("jarvis-desktop.exe" if os.name == "nt" else "jarvis-desktop")
    )
    if not binary.is_file() or not (ROOT / "apps/web/dist/index.html").is_file():
        raise SystemExit("Run make desktop-build first.")
    port = int(os.getenv("JARVIS_PORT", "18743"))
    if not 1 <= port <= 65535:
        raise SystemExit("Invalid port")
    os.environ["PYTHONPATH"] = str(ROOT / "apps/api")
    ensure(port)
    # Launch the shell with no backend configuration or model credentials.
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("JARVIS_", "GEMINI_", "GOOGLE_", "TELEGRAM_"))
    }
    env["JARVIS_PORT"] = str(port)
    env["JARVIS_CAPTURE_KEY"] = os.getenv("JARVIS_CAPTURE_KEY", "Ctrl+Alt+Space")
    raise SystemExit(subprocess.call([str(binary)], env=env))


if __name__ == "__main__":
    main()
