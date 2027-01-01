"""Validate checkpoints against the objective and live sources independently of the worker."""

import time
from hashlib import sha256

from jarvis import agent_planner as planner
from jarvis import agent_tools as tools
from jarvis import reference
from jarvis.agent_files import Blocked, deadline


def arguments(name, scope):
    if name == "reference":
        return {"reference": scope.source, "keyword": planner.keyword(scope.goal)}
    if name == "tasks":
        return {"revisions": scope.tasks}
    if name == "recall":
        return {"revisions": scope.memories}
    if name == "search":
        return {"project": scope.project, "keyword": planner.keyword(scope.goal)}
    if name in ("docs", "inspect"):
        return {"project": scope.project}
    raise Blocked("unknown_tool")


def verify(scope, plan, sources, report):
    until = time.monotonic() + 12
    planner.validate(scope, plan)
    if set(sources) != {s.tool for s in plan.steps}:
        raise Blocked("missing_evidence")
    for name, stored in sources.items():
        if name == "reference" and scope.source and not scope.source.folder:
            # Verify the single fetched snapshot without making a second network request.
            reference.require(scope.source)
            if (
                not stored.notes
                or stored.notes[0] != scope.source.target
                or stored.fingerprint != tools.digest(stored.notes)
                or stored.count != len(stored.notes) - 2
            ):
                raise Blocked("invalid_citation")
            continue
        if tools.invoke(name, arguments(name, scope)) != stored:
            raise Blocked(
                "stale_project"
                if name in {"search", "docs", "inspect"}
                else "selected_record_changed"
            )
        deadline(until)
    snapshots = {sources[k].fingerprint for k in ("inspect", "docs", "search") if k in sources}
    if len(snapshots) != int(scope.project is not None):
        raise Blocked("stale_project")
    if tools.invoke("summarize", {"scope": scope, "sources": sources}) != report:
        raise Blocked("invalid_report")
    body = report.markdown
    if tools.plain(scope.goal) not in body or "## Evidence" not in body:
        raise Blocked("invalid_report")
    expected = sorted(
        [f for source in sources.values() for f in source.findings], key=lambda f: f.priority
    )
    if report.findings != len(expected):
        raise Blocked("invalid_report")
    for f in expected:
        if any(tools.plain(field) not in body for field in (f.location, f.action, f.issue)):
            raise Blocked("invalid_citation")
    return sha256(body.encode()).hexdigest()
