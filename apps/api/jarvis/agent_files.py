"""Local project capabilities. Only server-configured directories can be granted."""

import os
import re
import stat
import time
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from jarvis.privacy import CREDENTIAL

MAX_FILE = 128 * 1024
MAX_BYTES = 2 * 1024 * 1024
MAX_FILES = 160
ALLOWED = {
    ".md",
    ".txt",
    ".rst",
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".json",
    ".css",
    ".toml",
    ".rs",
    ".go",
}
SKIP = {
    "node_modules",
    "target",
    "build",
    "dist",
    "vendor",
    "venv",
    "__pycache__",
    "coverage",
    "package-lock.json",
    "credentials.json",
    "secrets.json",
}
SAFE = re.compile(r"[\w][\w .+-]{0,119}")


class Blocked(Exception):
    """Only fixed reason codes, never private paths or OS diagnostics."""


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class Folder(Contract):
    path: str
    device: int
    inode: int


def deadline(until):
    if time.monotonic() >= until:
        raise TimeoutError()


def safe_name(name):
    return bool(
        SAFE.fullmatch(name)
        and not name.endswith((" ", "."))
        and name.casefold() not in SKIP
        and not CREDENTIAL.search(name)
    )


def check(info, directory=False):
    valid = (
        stat.S_ISDIR(info.st_mode)
        if directory
        else stat.S_ISREG(info.st_mode) and info.st_nlink == 1
    )
    if not valid or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise Blocked("unsafe_path")


@contextmanager
def windows_pin(path, directory):
    # Pin each ancestor against rename. Open reparse points themselves and reject them.
    import pywintypes
    import win32file

    try:
        handle = win32file.CreateFile(
            str(path),
            0,
            3,
            None,
            win32file.OPEN_EXISTING,
            0x00200000 | 0x02000000,  # OPEN_REPARSE_POINT and BACKUP_SEMANTICS
            None,
        )
    except pywintypes.error:
        raise Blocked("unsafe_path") from None
    try:
        check(path.lstat(), directory)
        yield path
    finally:
        handle.Close()


@contextmanager
def directory(parent, name):
    if os.name == "nt":
        with windows_pin(parent / name, True) as child:
            yield child
        return
    fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
    try:
        yield fd
    finally:
        os.close(fd)


def info(handle):
    return handle.lstat() if os.name == "nt" else os.fstat(handle)


@contextmanager
def root(path):
    from contextlib import ExitStack

    if (
        not path.is_absolute()
        or ".." in path.parts
        or len(path.parts) < 2
        or path.drive.startswith("\\")
    ):
        raise Blocked("unsafe_root")
    with ExitStack() as stack:
        handle = Path(path.anchor) if os.name == "nt" else stack.enter_context(directory(None, "/"))
        for part in path.parts[1:]:
            if os.name == "nt" and (":" in part or part.endswith((" ", "."))):
                raise Blocked("unsafe_root")
            handle = stack.enter_context(directory(handle, part))
        yield handle


def configured(kind):
    if kind not in ("projects", "outputs", "imports") or os.getenv("JARVIS_ROLE", "pc") != "pc":
        return []
    return list(
        dict.fromkeys(
            p for p in os.getenv("JARVIS_AGENT_" + kind.upper(), "").split(os.pathsep) if p
        )
    )


def grant(kind, value):
    if value not in configured(kind):
        raise Blocked("folder_not_approved")
    path = Path(value)
    if path == Path.home() or path == Path(path.anchor):
        raise Blocked("unsafe_root")
    with root(path) as handle:
        st = info(handle)
        return Folder(path=value, device=st.st_dev, inode=st.st_ino)


@contextmanager
def authorized(kind, folder):
    if folder.path not in configured(kind):
        raise Blocked("folder_revoked")
    with root(Path(folder.path)) as handle:
        st = info(handle)
        if (st.st_dev, st.st_ino) != (folder.device, folder.inode):
            raise Blocked("folder_changed")
        yield handle


def read(parent, name):
    if not safe_name(name):
        raise Blocked("unsafe_path")
    if os.name == "nt":
        with windows_pin(parent / name, False) as path, path.open("rb") as stream:
            return stream.read(MAX_FILE + 1)
    fd = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=parent)
    with os.fdopen(fd, "rb") as stream:
        check(os.fstat(fd))
        return stream.read(MAX_FILE + 1)


def scan(folder, until):
    """Return a bounded ephemeral text snapshot. No hidden, linked or binary input."""
    files: dict[str, str] = {}
    size = entries = skipped = 0

    def walk(handle, prefix, depth):
        nonlocal size, entries, skipped
        with os.scandir(handle) as listing:
            names = []
            for item in listing:
                deadline(until)
                entries += 1
                if entries > 2000:
                    raise Blocked("project_too_large")
                if not safe_name(item.name):
                    continue
                # Windows DirEntry.stat caches a zero link count. Use lstat for
                # the actual count and check the pinned handle again before reading.
                st = os.lstat(item.path) if os.name == "nt" else item.stat(follow_symlinks=False)
                is_dir = stat.S_ISDIR(st.st_mode)
                check(st, is_dir)
                names.append((item.name, is_dir))
        for name, is_dir in sorted(names):
            deadline(until)
            if is_dir:
                if depth >= 8:
                    raise Blocked("project_too_deep")
                with directory(handle, name) as child:
                    if info(child).st_dev != folder.device:
                        raise Blocked("unsafe_path")
                    walk(child, prefix + name + "/", depth + 1)
            elif Path(name).suffix.lower() in ALLOWED:
                data = read(handle, name)
                size += len(data)
                if len(files) >= MAX_FILES or size > MAX_BYTES or len(data) > MAX_FILE:
                    raise Blocked("project_too_large")
                try:
                    text = data.decode("utf-8-sig")
                except UnicodeDecodeError:
                    skipped += 1
                    continue
                if "\x00" in text or CREDENTIAL.search(text):
                    skipped += 1
                    continue
                files[prefix + name] = text

    with authorized("projects", folder) as handle:
        walk(handle, "", 0)
    if not files:
        raise Blocked("no_readable_files")
    return files, skipped


def report_name(key):
    if not re.fullmatch(r"[0-9a-f-]{36}", key):
        raise Blocked("invalid_target")
    return "jarvis-" + key + ".md"


def publish(folder, key, body, *, recover=False):
    """Create once. Reconcile an interrupted publish only against its exact bytes."""
    name = report_name(key)
    data = body.encode()
    if not data or len(data) > MAX_FILE:
        raise Blocked("report_size")
    with authorized("outputs", folder) as handle:
        if recover:
            # A missing report may have been removed by its owner. Do not recreate it.
            try:
                if read(handle, name) == data:
                    return sha256(data).hexdigest()
            except FileNotFoundError:
                pass
            raise Blocked("output_mismatch")
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
        try:
            if os.name == "nt":
                fd = os.open(handle / name, flags | os.O_BINARY, 0o600)
            else:
                fd = os.open(name, flags | os.O_NOFOLLOW, 0o600, dir_fd=handle)
        except FileExistsError:
            raise Blocked("target_exists") from None
        else:
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            if os.name != "nt":
                os.fsync(handle)
        if read(handle, name) != data:
            raise Blocked("output_mismatch")
    return sha256(data).hexdigest()
