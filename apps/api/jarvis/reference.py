"""Fixed destinations and bounded data projections. No caller-defined URLs or credentials."""

import importlib.util
import json
import os
import re
from html.parser import HTMLParser
from typing import Literal

from jarvis import agent_files as fs
from jarvis.agent_files import Blocked, Contract, Folder
from jarvis.privacy import CREDENTIAL

PAGES = {
    "python-json": "https://docs.python.org/3/library/json.html",
    "python-pathlib": "https://docs.python.org/3/library/pathlib.html",
    "python-sqlite": "https://docs.python.org/3/library/sqlite3.html",
}


class Reference(Contract):
    kind: Literal["official", "github", "calendar", "gmail"]
    target: str
    folder: Folder | None = None


def choices():
    result = {}
    if os.getenv("JARVIS_ROLE", "pc") != "pc":
        return result
    if importlib.util.find_spec("httpx2"):
        for name in os.getenv("JARVIS_OFFICIAL_PAGES", "").split(","):
            if name in PAGES:
                result[name] = Reference(kind="official", target=PAGES[name])
        repo = os.getenv("JARVIS_PUBLIC_REPO", "")
        if re.fullmatch(
            r"[a-zA-Z0-9-]{1,39}/[\w-][\w.-]{0,95}", repo, re.ASCII
        ) and not CREDENTIAL.search(repo):
            result["github"] = Reference(
                kind="github",
                target=f"https://api.github.com/repos/{repo}/issues?state=open&per_page=10",
            )
    for path in fs.configured("imports")[:1]:
        try:
            folder = fs.grant("imports", path)
        except (OSError, Blocked):
            continue
        for name in ("calendar", "gmail"):
            target = name + ".json"
            try:
                with fs.authorized("imports", folder) as handle:
                    stat = (
                        os.stat(target, dir_fd=handle, follow_symlinks=False)
                        if os.name != "nt"
                        else (handle / target).lstat()
                    )
                    fs.check(stat)
                if stat.st_size <= fs.MAX_FILE:
                    result[name] = Reference(kind=name, target=target, folder=folder)
            except (Blocked, OSError):
                continue
    return result


def require(ref):
    if ref not in choices().values():
        raise Blocked("source_revoked")


def fetch(ref, until):
    import httpx2

    require(ref)
    try:
        with (
            httpx2.Client(timeout=3, follow_redirects=False, trust_env=True) as client,
            client.stream(
                "GET",
                ref.target,
                headers={
                    "Accept-Encoding": "identity",
                    "Accept": "text/html" if ref.kind == "official" else "application/json",
                },
            ) as response,
        ):
            if (
                response.status_code != 200
                or response.headers.get("content-encoding", "identity") != "identity"
            ):
                raise Blocked("source_unavailable")
            data = bytearray()
            for chunk in response.iter_bytes():
                fs.deadline(until)
                if len(chunk) + len(data) > 512 * 1024:
                    raise Blocked("source_too_large")
                data.extend(chunk)
            return bytes(data)
    except httpx2.HTTPError:
        raise Blocked("source_unavailable") from None


class Paragraphs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.lines: list[str] = []
        self.words: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag in {"h1", "h2", "p"}:
            self.words = []
        if tag in {"script", "style"}:
            self.words = None

    def handle_endtag(self, tag):
        if self.words and tag in {"h1", "h2", "p"}:
            self.lines.append(" ".join("".join(self.words).split()))
            self.words = None

    def handle_data(self, data):
        if self.words is not None:
            self.words.append(data)


def extract(kind, text):
    if kind == "official":
        page = Paragraphs()
        page.feed(text)
        page.close()
        if not page.lines:
            raise Blocked("invalid_source")
        return [f"Paragraph {i} · {line}" for i, line in enumerate(page.lines, 1)]
    data = json.loads(text)
    if kind == "calendar":
        data = data["items"]
    if not isinstance(data, list) or len(data) > 250:
        raise Blocked("invalid_source")
    rows = []
    for i, item in enumerate(data, 1):
        if kind == "github":
            if "pull_request" in item:
                continue
            number = item["number"]
            if type(number) is not int or number < 1 or item["state"] != "open":
                raise Blocked("invalid_source")
            label = f"Issue #{number}"
            value = item["title"]
        elif kind == "calendar":
            if item.get("status") == "cancelled":
                continue
            start = item["start"].get("dateTime") or item["start"]["date"]
            label = f"Event {i} · {start}"
            value = item["summary"]
        else:
            label = f"Message {i}"
            headers = item["payload"]["headers"]
            value = next((h["value"] for h in headers if h["name"].lower() == "subject"), None)
        if not isinstance(value, str) or not value.strip():
            raise Blocked("invalid_source")
        rows.append(f"{label} · {value}")
    return sorted(rows, key=lambda r: r.split(" · ")[1]) if kind == "calendar" else rows


def read(ref, keyword, until):
    require(ref)
    if ref.folder:
        with fs.authorized("imports", ref.folder) as handle:
            data = fs.read(handle, ref.target)
        if len(data) > fs.MAX_FILE:
            raise Blocked("source_too_large")
    else:
        data = fetch(ref, until)
    try:
        rows = extract(ref.kind, data.decode("utf-8-sig"))
    except (ValueError, AttributeError, KeyError, TypeError, RecursionError):
        raise Blocked("invalid_source") from None
    if any(CREDENTIAL.search(line) for line in rows):
        raise Blocked("sensitive_source")
    matches = [row[:300] for row in rows if keyword.casefold() in row.casefold()]
    return [
        ref.target,
        f"{len(matches)} of {len(rows)} entries matched. Showing up to 10.",
        *matches[:10],
    ]
