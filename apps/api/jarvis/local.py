"""One local API and one supervised scheduler process."""

import os
import secrets
import signal
import socket
import subprocess
import sys
from pathlib import Path

import uvicorn
from dotenv import load_dotenv

from jarvis.db import migrate
from jarvis.desktop import exclusive, service_id


def main() -> None:
    load_dotenv(".env")
    if not (os.getenv("JARVIS_PASSWORD_HASH") or os.getenv("JARVIS_PASSWORD")):
        raise SystemExit("Set an owner password with make init before starting.")
    if not Path("apps/web/dist/index.html").is_file():
        raise SystemExit("Build the dashboard with make build before starting.")
    os.umask(0o077)
    port = int(os.getenv("JARVIS_PORT", "18743"))
    with exclusive("api"), socket.socket() as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            listener.bind(("127.0.0.1", port))
        except OSError:
            raise SystemExit(
                "Port unavailable. Choose another with JARVIS_PORT=18744 make run."
            ) from None
        migrate()
        secret = secrets.token_hex(32)
        with open(
            service_id(),
            "wb",
            opener=lambda p, f: os.open(p, f | getattr(os, "O_NOFOLLOW", 0), 0o600),
        ) as out:
            out.write(secret.encode())
        os.environ["JARVIS_INSTANCE"] = secret
        from jarvis.api import app

        server = uvicorn.Server(uvicorn.Config(app, access_log=False, timeout_graceful_shutdown=4))
        app.state.local_server = server
        print(f"Open http://127.0.0.1:{listener.getsockname()[1]}  (Ctrl+C to stop)", flush=True)
        with subprocess.Popen(
            [sys.executable, "-m", "jarvis.worker"], start_new_session=True
        ) as worker:
            # Let uvicorn unwind normally on SIGINT/SIGTERM, then reap the worker.
            signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
            try:
                server.run(sockets=[listener])
            except KeyboardInterrupt:
                pass
            finally:
                worker.terminate()
                try:
                    worker.wait(5)
                except subprocess.TimeoutExpired:
                    worker.kill()


if __name__ == "__main__":
    main()
