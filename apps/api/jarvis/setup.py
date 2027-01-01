"""Interactive bootstrap. Only a salted password hash is written to disk."""

import os
from getpass import GetPassWarning
from pathlib import Path

from argon2 import PasswordHasher

from jarvis.configure import hidden


def initialize(path: Path, password: str, confirmation: str) -> None:
    if not 12 <= len(password) <= 256 or not password.strip():
        raise ValueError("Use a unique password between 12 and 256 characters.")
    if password != confirmation:
        raise ValueError("Passwords do not match.")
    encoded = PasswordHasher().hash(password)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as file:
        file.write(f"JARVIS_PASSWORD_HASH='{encoded}'\nJARVIS_DB=./jarvis.sqlite\n")


def main() -> None:
    path = Path(".env")
    if path.exists():
        raise SystemExit("Keeping your existing .env. See docs/operations/LOCAL_RUN.md.")
    try:
        initialize(path, hidden("New owner password: "), hidden("Confirm password: "))
    except (GetPassWarning, EOFError, KeyboardInterrupt):
        raise SystemExit("Password setup needs an interactive terminal.") from None
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc)) from None
    print("Saved the password hash to .env. Start JARVIS with make run.")


if __name__ == "__main__":
    main()
