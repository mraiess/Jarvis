"""Create or load private connector settings. Never contact a provider."""

import argparse
import os
import re
import stat
import warnings
from getpass import GetPassWarning, getpass
from pathlib import Path

from dotenv import dotenv_values

FIELDS = {
    "gemini": {
        "GEMINI_API_KEY",
        "GEMINI_MODEL",
        "ALLOW_PAID_MODELS",
        "GEMINI_PROBE_RPM",
        "GEMINI_PROBE_RPD",
        "GEMINI_PROBE_TPM",
    },
    "telegram": {
        "TELEGRAM_BOT_TOKEN",
        "TELEGRAM_OWNER_ID",
        "TELEGRAM_TIMEZONE",
        "TELEGRAM_QUIET_START",
        "TELEGRAM_QUIET_END",
    },
}


def load_private(provider: str) -> None:
    """Accept only the connector's fields, and leave process settings in charge."""
    path = Path(".env." + provider)
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, encoding="utf-8") as stream:
            info = os.fstat(fd)
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_uid != os.getuid()
                or info.st_mode & 0o077
                or info.st_size > 8192
            ):
                raise ValueError()
            values = dotenv_values(stream=stream, interpolate=False)
            if values.keys() - FIELDS[provider]:
                raise ValueError()
            for name, value in values.items():
                if value is not None:
                    os.environ.setdefault(name, value)
    except FileNotFoundError:
        return
    except (ValueError, OSError):
        raise SystemExit(
            f"Check {path} ownership, permissions (0600) and fields. No connection made."
        ) from None


def hidden(prompt: str) -> str:
    with warnings.catch_warnings():
        warnings.simplefilter("error", GetPassWarning)
        return getpass(prompt)


def configure(provider: str) -> None:
    path = Path(".env." + provider)
    if path.exists() or path.is_symlink():
        raise FileExistsError()
    if provider == "telegram":
        from jarvis.telegram import Config

        owner = int(hidden("Your numeric Telegram account ID: "))
        token = hidden("Dedicated bot token: ")
        Config(owner, token)
        content = f"TELEGRAM_OWNER_ID={owner}\nTELEGRAM_BOT_TOKEN={token}\n"
    else:
        from jarvis.gemini_probe import REVIEWED_MODELS

        model = input("Reviewed Flash-Lite model ID: ").strip()
        if model not in REVIEWED_MODELS:
            raise ValueError()
        key = hidden("Existing Gemini key: ")
        if not re.fullmatch("[A-Za-z0-9_-]{16,256}", key):
            raise ValueError()
        content = f"GEMINI_MODEL={model}\nGEMINI_API_KEY={key}\nALLOW_PAID_MODELS=false\n"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(content)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("provider", choices=FIELDS)
    args = parser.parse_args()
    try:
        configure(args.provider)
    except FileExistsError:
        raise SystemExit("Keeping existing settings. Edit the private file locally.") from None
    except (ValueError, OSError, EOFError, KeyboardInterrupt, GetPassWarning):
        raise SystemExit("Check the local terminal, input format and file permissions.") from None
    print("Private configuration saved. No connection made or credentials verified.")


if __name__ == "__main__":
    main()
