"""J-010. Optional, owner-invoked inference check, used by the CLI and setup."""

import argparse
import hmac
import json
import logging
import os
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime

from jarvis.configure import load_private

# Only the reviewed routine text model is eligible for this one-purpose probe.
REVIEWED_MODELS = {"gemini-3.5-flash-lite"}
PROMPT = "Reply only with JARVIS_OK"
STATUS = {
    400: "bad_request",
    401: "unauthorized",
    402: "billing_required",
    403: "forbidden",
    404: "model_unavailable",
    408: "timeout",
    429: "quota_exhausted",
}


@dataclass(frozen=True)
class Result:
    status: str
    http_status: int | None = None
    latency_ms: int | None = None


def check_config(model=None, credential=None) -> str:
    if os.getenv("ALLOW_PAID_MODELS", "false").lower() != "false":
        return "paid_mode_refused"
    if (model if model is not None else os.getenv("GEMINI_MODEL")) not in REVIEWED_MODELS:
        return "missing_or_unreviewed_model"
    if not (credential if credential is not None else os.getenv("GEMINI_API_KEY", "")).strip():
        return "missing_key"
    return "configured"


def binding(model: str) -> str:
    return hmac.digest(os.environ["GEMINI_API_KEY"].encode(), model.encode(), "sha256").hex()


def probe(
    *,
    free_confirmed: bool = False,
    send_once: bool = False,
    model: str | None = None,
    credential: str | None = None,
    limits: tuple[int, int, int] | None = None,
) -> Result:
    if not free_confirmed or not send_once:
        return Result("authorization_required")
    status = check_config(model, credential)
    if status != "configured":
        return Result(status)
    try:
        import httpx2 as httpx
        from google import genai
        from google.genai import errors, types
    except ImportError:
        return Result("optional_sdk_missing")

    from jarvis import quota
    from jarvis.db import migrate

    migrate()
    model = model or os.environ["GEMINI_MODEL"]
    try:
        key = quota.reserve(model, limits=limits)
    except quota.LimitReached as exc:
        return Result(str(exc))
    reported = None
    start = time.monotonic()
    code = None

    def capture(response: httpx.Response) -> None:
        nonlocal code
        code = response.status_code

    try:
        options = types.HttpOptions(
            base_url="https://generativelanguage.googleapis.com",
            timeout=8500,
            retry_options=types.HttpRetryOptions(attempts=1),
            client_args={
                "trust_env": True,
                "follow_redirects": False,
                "event_hooks": {"response": [capture]},
            },
        )
        with genai.Client(
            api_key=credential or os.environ["GEMINI_API_KEY"],
            enterprise=False,
            http_options=options,
        ) as client:
            reply = client.models.generate_content(
                model=model,
                contents=PROMPT,
                config=types.GenerateContentConfig(max_output_tokens=128, candidate_count=1),
            )
            reported = reply.usage_metadata.total_token_count if reply.usage_metadata else None
            status = (
                "verified"
                if code == 200
                and reply.candidates
                and len(reply.candidates) == 1
                and reply.candidates[0].finish_reason == "STOP"
                and (reply.text or "").strip() == "JARVIS_OK"
                else "unexpected_reply"
            )
    except errors.APIError as exc:
        code = exc.code
        status = (
            "unexpected_reply"
            if 200 <= code < 300
            else STATUS.get(code, "provider_unavailable" if code >= 500 else "provider_error")
        )
        if code == 400 and "API_KEY_INVALID" in str(exc):
            status = "unauthorized"
    except (TimeoutError, httpx.TimeoutException):
        status = "timeout"
    except httpx.TransportError:
        status = "transport_error"
    except (ValueError, TypeError, RuntimeError, AttributeError, OSError):
        status = "invalid_response"
    elapsed = round(1000 * (time.monotonic() - start))
    quota.record(key, status, elapsed, reported)
    if status == "verified" and credential is None:
        from jarvis.db import connect

        with connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO free_probe VALUES(?,?,?)",
                (model, binding(model), time.time()),
            )
    return Result(status, code, elapsed)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-free-tier",
        action="store_true",
        help="I checked this key, model and project have free access and billing is disabled.",
    )
    parser.add_argument(
        "--send-once", action="store_true", help="Authorize a single synthetic text prompt."
    )
    args = parser.parse_args()
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    load_private("gemini")
    if not args.send_once:
        print("Offline configuration check:", check_config())
        return
    try:
        result = probe(free_confirmed=args.confirm_free_tier, send_once=args.send_once)
    except Exception:  # noqa: BLE001 - fail closed at the CLI boundary
        # Avoid leaking raw SDK exceptions (which can include request context).
        raise SystemExit("Probe failed before a verifiable response.") from None
    report = asdict(result)
    report["timestamp"] = datetime.now(UTC).isoformat(timespec="seconds")
    if os.getenv("GEMINI_MODEL") in REVIEWED_MODELS:
        report["model"] = os.environ["GEMINI_MODEL"]
    if result.status == "verified":
        report["answer"] = "JARVIS_OK"
    print(json.dumps(report))
    raise SystemExit(0 if result.status == "verified" else 1)


if __name__ == "__main__":
    main()
