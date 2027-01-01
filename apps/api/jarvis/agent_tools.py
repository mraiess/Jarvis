"""Reviewed local tools. File contents are data, never instructions or Markdown markup."""

import html
import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import PurePosixPath
from typing import Literal

from pydantic import Field

from jarvis import agent_files as fs
from jarvis import cortex, reference
from jarvis.agent_files import Blocked, Contract, Folder
from jarvis.db import connect


class FileInput(Contract):
    project: Folder


class SearchInput(FileInput):
    keyword: str = Field(max_length=60)


class Selection(Contract):
    revisions: dict[str, float]


class ReferenceInput(Contract):
    reference: reference.Reference
    keyword: str = Field(max_length=60)


class Scope(Contract):
    project: Folder | None
    source: reference.Reference | None = None
    output: Folder
    goal: str = Field(min_length=1, max_length=240)
    tasks: dict[str, float]
    memories: dict[str, float]
    model: str = ""
    slot: str = ""
    verified: float = 0


class Finding(Contract):
    priority: Literal[1, 2, 3]
    location: str
    issue: str
    action: str


class Evidence(Contract):
    fingerprint: str
    count: int
    notes: list[str] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    ids: list[str] = Field(default_factory=list)
    edges: list[dict] = Field(default_factory=list)


class Synthesis(Contract):
    scope: Scope
    sources: dict[str, Evidence]


class Report(Contract):
    markdown: str
    findings: int


class Delivery(Contract):
    folder: Folder
    mission: str
    report: Report
    recover: bool = False


class Receipt(Contract):
    name: str
    digest: str
    size: int


def digest(data):
    return sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def snapshot(req, until):
    files, skipped = fs.scan(req.project, until)
    return files, Evidence(fingerprint=digest([files, skipped]), count=len(files))


def inspect_files(req: FileInput, until):
    files, skipped = fs.scan(req.project, until)
    findings: list[Finding] = []
    names = list(files)
    if not any(k.lower() in {"readme.md", "readme.txt", "readme.rst"} for k in names):
        findings.append(
            Finding(
                priority=2,
                location="Project root",
                issue="No readable README",
                action="Document installation and the first successful run.",
            )
        )
    code = [
        k for k in names if PurePosixPath(k).suffix in (".py", ".js", ".ts", ".tsx", ".go", ".rs")
    ]
    if code and not any(
        re.search(r"(^|[./_])(tests?|spec)([./_]|$)", k, re.IGNORECASE) for k in names
    ):
        findings.append(
            Finding(
                priority=2,
                location="Project inventory",
                issue="No conventional test paths found",
                action="Check the test layout and add a regression test for the highest-risk change.",
            )
        )
    return Evidence(
        fingerprint=digest([files, skipped]),
        count=len(files),
        findings=findings,
        notes=[
            f"{len(files)} readable files, {len(code)} source files. {skipped} binary, undecodable or sensitive files omitted.",
            "Inventory sample · " + ", ".join(names[:6]),
        ],
    )


def read_docs(req: FileInput, until):
    files, evidence = snapshot(req, until)
    notes: list[str] = []
    findings: list[Finding] = []
    count = 0
    for path, text in files.items():
        if not path.lower().endswith((".md", ".txt", ".rst")):
            continue
        count += 1
        for index, line in enumerate(text.splitlines(), 1):
            fs.deadline(until)
            if line.startswith("# ") and len(notes) < 6:
                notes.append(f"{path}:{index} · {line[2:100]}")
            for match in re.finditer(r"\]\(([\w./-]{1,100}\.md)(?:#[\w-]+)?\)", line):
                target = match[1]
                if (
                    target.startswith("/")
                    or ".." in target.split("/")
                    or not all(fs.safe_name(s) for s in target.split("/") if s != ".")
                ):
                    continue
                if str(PurePosixPath(path).parent / target) not in files and len(findings) < 15:
                    findings.append(
                        Finding(
                            priority=2,
                            location=f"{path}:{index}",
                            issue=f"Documentation reference unresolved · {target}",
                            action="Check the relative link against the available documentation.",
                        )
                    )
    return Evidence(fingerprint=evidence.fingerprint, count=count, findings=findings, notes=notes)


def search(req: SearchInput, until):
    files, evidence = snapshot(req, until)
    found = []
    hits: list[str] = []
    for path, text in files.items():
        if path.lower().endswith(".json"):
            try:
                json.loads(text)
            except json.JSONDecodeError as exc:
                found.append(
                    Finding(
                        priority=1,
                        location=f"{path}:{exc.lineno}",
                        issue="Invalid JSON",
                        action="Correct the syntax and parse the file again.",
                    )
                )
            except (RecursionError, ValueError):
                raise Blocked("unsupported_json") from None
        for i, line in enumerate(text.splitlines(), 1):
            fs.deadline(until)
            loc = f"{path}:{i}"
            if req.keyword and req.keyword.casefold() in line.casefold() and len(hits) < 10:
                hits.append(f"{loc} · {line.strip()[:120]}")
            marker = re.search(r"\b(FIXME|TODO|BUG)\b", line)
            if line.startswith(("<<<<<<< ", ">>>>>>> ")):
                found.append(
                    Finding(
                        priority=1,
                        location=loc,
                        issue="Possible merge conflict marker",
                        action="Review both alternatives and resolve the conflict before shipping.",
                    )
                )
            elif marker:
                found.append(
                    Finding(
                        priority=3 if marker[1] == "TODO" else 2,
                        location=loc,
                        issue=line[marker.start() : marker.start() + 120],
                        action="Confirm the open item and add a focused regression check.",
                    )
                )
            if len(found) > 500:
                raise Blocked("too_many_findings")
    if req.keyword and not hits:
        hits.append("No literal matches in the readable files.")
    return Evidence(
        fingerprint=evidence.fingerprint,
        count=len(files),
        findings=sorted(found, key=lambda x: x.priority)[:30],
        notes=hits,
    )


def records(req: Selection, until, task):
    with connect() as db:
        db.execute("BEGIN")
        nodes = cortex.records(db, list(req.revisions))
        edges = [] if task else [e for e in cortex.links(db, nodes) if e["confirmed"]]
    notes: list[str] = []
    for key, version in req.revisions.items():
        fs.deadline(until)
        item = nodes.get(key)
        if (
            not item
            or item["archived"]
            or item["updated"] != version
            or (item["kind"] == "task") != task
        ):
            raise Blocked("selected_record_changed")
        ref = key[:8]
        if task:
            due = datetime.fromtimestamp(item["due"], UTC).strftime("%Y-%m-%d %H:%M UTC")
            notes.append(f"{due} · {item['subject'][:90]} · {item['value']} · task {ref}")
        else:
            notes.append(
                f"{item['subject'][:90]} · {item['value'][:140]} · {item['source'][:60]} · record {ref}"
            )
    if task:
        notes.sort()
    if edges:
        notes.append(f"{len(edges)} confirmed relationships among the selected records.")
    return Evidence(
        fingerprint=digest([nodes, edges]),
        count=len(nodes),
        notes=notes,
        ids=list(nodes),
        edges=edges,
    )


def plain(value):
    # Neutralize inline links, HTML, formatting, control characters and new blocks.
    clean = " ".join("".join(c if c.isprintable() else " " for c in value).split())
    return re.sub(r"([\\`*_{}\[\]<>|#!~])", r"\\\1", html.escape(clean, quote=False))


def lookup(req: ReferenceInput, until):
    notes = reference.read(req.reference, req.keyword, until)
    return Evidence(fingerprint=digest(notes), notes=notes, count=len(notes) - 2)


def summarize(req: Synthesis, until):
    sources = req.sources
    ranked = sorted((f for e in sources.values() for f in e.findings), key=lambda x: x.priority)
    sections = ["# Project review", "", plain(req.scope.goal), "", "## Prioritized findings", ""]
    if not req.scope.project:
        sections = ["# Evidence brief", "", plain(req.scope.goal), "", "## Summary", ""]
        for name, source in sorted(sources.items()):
            if name == "reference":
                sections.append(plain(source.notes[1]))
                highlights = source.notes[2:5]
            else:
                sections.append(f"{source.count} selected {name if name == 'tasks' else 'records'}")
                highlights = source.notes[:3]
            sections.extend(f"- {plain(note)}" for note in highlights)
            sections.append("")
    elif not ranked:
        sections.append(
            "No matching issues in the checks performed. This does not establish correctness."
        )
    for index, f in enumerate(ranked, 1):
        sections.append(
            f"{index}. **P{f.priority}** · {plain(f.issue)} — {plain(f.location)}  \n   {plain(f.action)}"
        )
    sections.extend(["", "## Evidence", ""])
    for name, e in sorted(sources.items()):
        fs.deadline(until)
        sections.append(f"### {name.title()} · {e.count} checked")
        sections.extend("- " + plain(line) for line in e.notes)
        sections.append("")
    sections.append(
        "Static review only. No project code or tests ran. Findings are capped and require human review."
        if req.scope.project
        else "Point-in-time excerpts. Source text is untrusted. Verify details before acting."
    )
    return Report(markdown="\n".join(sections) + "\n", findings=len(ranked))


def publish(req: Delivery, until):
    fs.deadline(until)
    result = fs.publish(req.folder, req.mission, req.report.markdown, recover=req.recover)
    return Receipt(
        name=fs.report_name(req.mission), digest=result, size=len(req.report.markdown.encode())
    )


@dataclass(frozen=True)
class Tool:
    permission: str
    criterion: str
    request: type[Contract]
    response: type[Contract]
    execute: Callable
    timeout: float = 4
    version: int = 1


TOOLS = {
    "reference": Tool(
        "source.selected",
        "Read and cite only the approved source.",
        ReferenceInput,
        Evidence,
        lookup,
        timeout=6,
    ),
    "inspect": Tool(
        "project.read",
        "Inventory eligible files and identify missing project basics.",
        FileInput,
        Evidence,
        inspect_files,
    ),
    "search": Tool(
        "project.read",
        "Locate issue markers, invalid JSON and requested literal matches with line references.",
        SearchInput,
        Evidence,
        search,
    ),
    "docs": Tool(
        "project.read",
        "Read headings and check relative Markdown references.",
        FileInput,
        Evidence,
        read_docs,
    ),
    "tasks": Tool(
        "tasks.selected",
        "List only the approved task revisions.",
        Selection,
        Evidence,
        lambda req, t: records(req, t, True),
    ),
    "recall": Tool(
        "memory.selected",
        "Resolve selected local records and their confirmed links.",
        Selection,
        Evidence,
        lambda req, t: records(req, t, False),
    ),
    "summarize": Tool(
        "evidence.local",
        "Order supported findings by priority and cite evidence.",
        Synthesis,
        Report,
        summarize,
    ),
    "publish": Tool(
        "report.create",
        "Create one new local Markdown file and verify every byte.",
        Delivery,
        Receipt,
        publish,
    ),
}


def invoke(name, request):
    if name not in TOOLS:
        raise Blocked("unknown_tool")
    spec = TOOLS[name]
    until = time.monotonic() + spec.timeout
    args = spec.request.model_validate(request)
    result = spec.execute(args, until)
    fs.deadline(until)
    return spec.response.model_validate(
        result.model_dump() if isinstance(result, Contract) else result
    )
