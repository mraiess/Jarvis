"""Foreground Linux agent. Outbound loopback health reporting only."""

import argparse
import http.client
import json
import os
import re
import stat
import sys
import time
from getpass import GetPassWarning
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from jarvis.configure import hidden
from jarvis.device_protocol import Claim, Health, Heartbeat, enrollment, fingerprint, sample

IDENTITY = Path(".jarvis-device.key")


def request(port: int, route: str, data: bytes) -> dict:
    client = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        client.request(
            "POST", "/api/v1/device/" + route, data, {"Content-Type": "application/json"}
        )
        response = client.getresponse()
        if response.status != 200:
            raise ValueError("Request rejected.")
        result = json.loads(response.read(1024))
        if not isinstance(result, dict) or not result:
            raise ValueError()
        return result
    finally:
        client.close()


def pair(port: int, code: str) -> str:
    if IDENTITY.is_symlink() or IDENTITY.exists():
        raise FileExistsError()
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes_raw().hex()
    payload = Claim(
        code=code, public_key=public, signature=private.sign(enrollment(code, public)).hex()
    )
    reply = request(port, "claim", payload.model_dump_json().encode())
    key = reply.get("device_id")
    if not isinstance(key, str) or not re.fullmatch("[0-9a-f]{32}", key):
        raise ValueError()
    fd = os.open(IDENTITY, os.O_WRONLY | os.O_EXCL | os.O_CREAT, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(bytes.fromhex(key) + private.private_bytes_raw())
    return fingerprint(public)


def identity() -> tuple[str, Ed25519PrivateKey]:
    fd = os.open(IDENTITY, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_mode & 0o077
            or info.st_uid != os.getuid()
            or info.st_size != 48
        ):
            raise ValueError()
        raw = stream.read(48)
    return raw[:16].hex(), Ed25519PrivateKey.from_private_bytes(raw[16:])


def report(port: int) -> None:
    key, private = identity()
    health = Health(
        device_id=key,
        sent_ms=time.time_ns() // 1000000,
        platform="Linux",
        cpu_count=os.cpu_count() or 1,
        load_one=round(os.getloadavg()[0], 2),
    )
    payload = Heartbeat(**health.model_dump(), signature=private.sign(sample(health)).hex())
    if request(port, "heartbeat", payload.model_dump_json().encode()).get("accepted") is not True:
        raise ValueError()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["pair", "run", "once", "fingerprint"])
    args = parser.parse_args()
    if sys.platform != "linux":
        raise SystemExit("Only Linux is supported for device reporting.")
    try:
        port = int(os.getenv("JARVIS_PORT", "18743"))
        if not 1 <= port <= 65535:
            raise ValueError()
        if args.operation == "pair":
            if IDENTITY.exists() or IDENTITY.is_symlink():
                raise FileExistsError()
            print("Only pair with your own dashboard. The device can report Linux health only.")
            mark = pair(port, hidden("Single-use pairing code: ").strip())
            print("Compare this fingerprint in Devices before confirming:", mark)
        elif args.operation == "fingerprint":
            print(fingerprint(identity()[1].public_key().public_bytes_raw().hex()))
        else:
            report(port)
            print("Read-only health accepted.", flush=True)
            if args.operation == "run":
                print("Reporting every 10 seconds. Press Ctrl+C to disconnect.", flush=True)
                while True:
                    time.sleep(10)
                    report(port)
    except FileExistsError:
        raise SystemExit(
            "Keeping the existing identity. Use make device-fingerprint to check it."
        ) from None
    except (ValueError, OSError, GetPassWarning, EOFError, http.client.HTTPException):
        raise SystemExit(
            "Device stopped. Check local pairing, permissions, clock and dashboard status."
        ) from None
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
