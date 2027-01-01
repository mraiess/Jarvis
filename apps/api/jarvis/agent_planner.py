"""Constrained planner. The policy owns arguments, validation and all writes."""

import re
from typing import Literal

from pydantic import Field

from jarvis.agent_files import Blocked, Contract
from jarvis.agent_tools import Scope

ReadTool = Literal["inspect", "docs", "search", "tasks", "recall"]


class Action(Contract):
    tool: ReadTool
    after: list[ReadTool] = Field(max_length=4)
    effort: int = Field(ge=1, le=4)


class Blueprint(Contract):
    version: Literal[1]
    steps: list[Action] = Field(min_length=1, max_length=5)


def keyword(goal):
    match = re.search(r'["“]([^"”\n]{1,60})["”]', goal)
    return match[1] if match else ""


def required(scope: Scope):
    goal = scope.goal.casefold()
    if not keyword(goal) and not re.search(
        r"\b(project|codebase|repo|repository|docs?|documentation|readme|files?|markdown|audit|issues?|problems?)\b",
        goal,
    ):
        raise Blocked("unsupported_objective")
    if re.search(
        r"\b(deploy|delete|overwrite|send|upload|purchase|email|install|publish|execute|commit|push|pay|modify|rewrite|build|implement|create a website|run|rename|remove|fix|repair|edit|change|download)\b",
        goal,
    ):
        raise Blocked("unsupported_effect")
    if not keyword(goal) and not re.search(
        r"\b(inspect|review|audit|check|report|search|find|identify|list|scan|prioriti\w*|analyse|analyze|examine|problems?|issues?)\b",
        goal,
    ):
        raise Blocked("unsupported_objective")
    names = ["inspect"]
    if re.search(
        r"\b(project|repo|repository|audit|docs?|documentation|readme|review|problems?|issues?)\b",
        goal,
    ):
        names.append("docs")
    if (
        len(names) == 1
        or keyword(goal)
        or re.search(
            r"\b(scan|prioriti\w*|problems?|issues?|bugs?|audit|code|search|fixme|todo|find|review)\b",
            goal,
        )
    ):
        names.append("search")
    if scope.tasks:
        names.append("tasks")
    if scope.memories:
        names.append("recall")
    return names


def validate(scope, plan):
    seen: set[str] = set()
    permitted = set(required(scope))
    for action in plan.steps:
        if (
            action.tool in seen
            or not set(action.after) <= seen
            or len(set(action.after)) != len(action.after)
        ):
            raise Blocked("invalid_dependencies")
        seen.add(action.tool)
    if not permitted <= seen or seen - permitted - {"docs", "search"}:
        raise Blocked("invalid_scope")
    return plan


def local(scope):
    return validate(
        scope,
        Blueprint(
            version=1,
            steps=[
                Action(tool=name, after=[], effort=2 if name in {"search", "docs"} else 1)
                for name in required(scope)
            ],
        ),
    )
