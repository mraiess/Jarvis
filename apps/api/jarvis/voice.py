"""Optional, read-only English voice queries. No file or transcript storage."""

import re
import shutil
import subprocess
import time
from dataclasses import dataclass, field

import httpx2

from jarvis.db import connect, is_paused, paused

MAX_BYTES = 512 * 1024
MAX_SECONDS = 10
GUIDE = 'Voice accepts short English queries. Say "system status", "list tasks" for a count or "help me".'
UNAVAILABLE = "I couldn't verify that voice query. Use /status, /tasks or /help."
STOPPED = "Voice queries are paused."
GRAMMAR = "#JSGF V1.0; grammar queries; public <query> = system status | list tasks | help me ;"


class InvalidAudio(Exception):
    """Invalid, incomplete or unsupported media. Contains no remote data."""


@dataclass(frozen=True)
class Note:
    file_id: str = field(repr=False)
    unique_id: str = field(repr=False)
    size: int
    duration: int


def parse(voice: object) -> Note | None:
    if not isinstance(voice, dict) or voice.get("mime_type") not in ("audio/ogg", "audio/opus"):
        return None
    fid, unique = voice.get("file_id"), voice.get("file_unique_id")
    size, duration = voice.get("file_size"), voice.get("duration")
    if (
        not isinstance(fid, str)
        or not isinstance(unique, str)
        or not re.fullmatch("[A-Za-z0-9_-]{1,512}", fid)
        or not re.fullmatch("[A-Za-z0-9_-]{1,512}", unique)
        or type(size) is not int
        or not 0 < size <= MAX_BYTES
        or type(duration) is not int
        or not 1 <= duration <= MAX_SECONDS
    ):
        return None
    return Note(fid, unique, size, duration)


def download(client: httpx2.Client, token: str, note: Note, info: object) -> bytes:
    if not isinstance(info, dict):
        raise InvalidAudio()
    path = info.get("file_path")
    if (
        info.get("file_unique_id") != note.unique_id
        or type(info.get("file_size")) is not int
        or info["file_size"] != note.size
        or not isinstance(path, str)
        or not re.fullmatch(r"voice/[A-Za-z0-9_-]{1,128}\.(?:oga|ogg|opus)", path)
    ):
        raise InvalidAudio()
    url = "https://api.telegram.org/file/bot" + token + "/" + path
    data = bytearray()
    deadline = time.monotonic() + 8
    with client.stream(
        "GET", url, timeout=5, follow_redirects=False, headers={"Accept-Encoding": "identity"}
    ) as response:
        if (
            response.status_code != 200
            or response.headers.get("content-encoding", "identity") != "identity"
        ):
            raise InvalidAudio()
        for block in response.iter_raw():
            if len(data) + len(block) > note.size or time.monotonic() > deadline:
                raise InvalidAudio()
            data.extend(block)
    if len(data) != note.size:
        raise InvalidAudio()
    return bytes(data)


def normalize(data: bytes, seconds: int) -> bytes:
    """Decode a bounded mono Ogg Opus note in an isolated pipe-only child process."""
    if not (
        1 <= seconds <= MAX_SECONDS
        and len(data) <= MAX_BYTES
        and data.startswith(b"OggS\x00\x02")
        and data[26:28] == b"\x01\x13"
        and data[28:38] == b"OpusHead\x01\x01"
    ):
        raise InvalidAudio()
    binary = shutil.which("ffmpeg")
    if not binary:
        raise InvalidAudio()
    try:
        result = subprocess.run(
            [
                binary,
                "-nostdin",
                "-v",
                "error",
                "-xerror",
                "-max_alloc",
                "8388608",
                "-protocol_whitelist",
                "pipe",
                "-threads",
                "1",
                "-f",
                "ogg",
                "-c:a",
                "opus",
                "-i",
                "pipe:0",
                "-map",
                "0:a:0",
                "-t",
                str(MAX_SECONDS + 0.1),
                "-ar",
                "16000",
                "-ac",
                "1",
                "-f",
                "s16le",
                "pipe:1",
            ],
            env={},
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=5,
            check=True,
        )
    except (subprocess.SubprocessError, OSError):
        raise InvalidAudio() from None
    if not 6400 <= len(result.stdout) <= min(seconds + 1, MAX_SECONDS) * 32000:
        raise InvalidAudio()
    return result.stdout


def decoder():
    from pocketsphinx import Decoder

    engine = Decoder(lm=None, loglevel="FATAL")
    engine.add_jsgf_string("queries", GRAMMAR)
    engine.activate_search("queries")
    return engine


def recognize(pcm: bytes) -> str | None:
    engine = decoder()
    engine.start_utt()
    engine.process_raw(pcm, full_utt=True)
    engine.end_utt()
    hypothesis = engine.hyp()
    return hypothesis.hypstr if hypothesis else None


def answer(client: httpx2.Client, token: str, note: Note, info: object) -> str:
    if paused():
        return STOPPED
    try:
        data = download(client, token, note, info)
        if paused():
            return STOPPED
        phrase = recognize(normalize(data, note.duration))
    except (InvalidAudio, httpx2.HTTPError, ImportError, RuntimeError, ValueError, OSError):
        return UNAVAILABLE
    return reply(phrase)


def reply(phrase: str | None) -> str:
    # A constrained recognizer can mishear unrelated speech. No command execution,
    # free-form transcripts, private task titles or content from the file enter a reply.
    with connect() as db:
        if is_paused(db):
            return STOPPED
        if phrase == "list tasks":
            count = db.execute("SELECT count(*) FROM tasks WHERE status='pending'").fetchone()[0]
            return f"Pending local reminders · {count}. Use /tasks for details."
        if phrase == "system status":
            worker = db.execute("SELECT last_seen FROM worker_status").fetchone()
            recent = worker and 0 <= time.time() - worker[0] < 15
            return "Local jobs enabled. Worker " + ("online." if recent else "unconfirmed.")
        if phrase == "help me":
            return GUIDE
    return UNAVAILABLE
