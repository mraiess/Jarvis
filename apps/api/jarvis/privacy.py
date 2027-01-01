"""Guard common credential shapes before persisting local owner input."""

import re

from fastapi import HTTPException

CREDENTIAL = re.compile(
    r"""(?ix)
    (?:password|passwd|api[\s_-]?key|client[\s_-]?secret|(?:bot|access|refresh)[\s_-]?token|token)
        \s*["']?\s*(?:[:=]|\bis\b)
    |\bbearer\s+\S+
    |-----BEGIN [^-]*PRIVATE KEY
    |\b(?:sk-[\w-]{16,}|gh[pousr]_\w{16,}|github_pat_\w{16,}|AIza[\w-]{30,})
    |\b\d{7,12}:[\w-]{30,}
    """
)


def check_private(*fields: str) -> None:
    if any(CREDENTIAL.search(field) for field in fields):
        raise HTTPException(422, "A possible credential was detected. Remove it before saving.")
    if any(not field.strip() for field in fields):
        raise HTTPException(422, "Enter text in every required field.")
