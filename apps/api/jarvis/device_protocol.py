"""The only device capability is reporting a Linux health sample to the local API."""

import hashlib
import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

HexKey = Annotated[str, Field(pattern="^[0-9a-f]{64}$")]
Signature = Annotated[str, Field(pattern="^[0-9a-f]{128}$")]
DeviceId = Annotated[str, Field(pattern="^[0-9a-f]{32}$")]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Claim(Strict):
    code: str = Field(pattern="^[A-Za-z0-9_-]{32}$", repr=False)
    public_key: HexKey
    signature: Signature = Field(repr=False)


class Health(Strict):
    device_id: DeviceId
    sent_ms: int = Field(ge=1, lt=2**53)
    platform: Literal["Linux"]
    cpu_count: int = Field(ge=1, le=65536)
    load_one: float | None = Field(ge=0, le=10**6)


class Heartbeat(Health):
    signature: Signature = Field(repr=False)


def fingerprint(public_key: str) -> str:
    return hashlib.sha256(bytes.fromhex(public_key)).hexdigest()


def enrollment(code: str, public_key: str) -> bytes:
    return f"jarvis-device-v1/claim/{code}/{public_key}".encode()


def sample(health: Health) -> bytes:
    fields = health.model_dump(exclude={"signature"})
    return (
        b"jarvis-device-v1/health/"
        + json.dumps(fields, sort_keys=True, separators=(",", ":")).encode()
    )
