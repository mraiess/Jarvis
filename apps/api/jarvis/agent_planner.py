"""Constrained planner. The policy owns arguments, validation and all writes."""

import re
from typing import Literal

from pydantic import Field

from jarvis.agent_files import Blocked, Contract
from jarvis.agent_tools import Scope

ReadTool = Literal["inspect", "docs", "search", "tasks", "recall", "reference"]


class Action(Contract):
    tool: ReadTool
    after: list[ReadTool] = Field(max_length=4)
    effort: int = Field(ge=1, le=4)


class Blueprint(Contract):
    version: Literal[1]
    steps: list[Action] = Field(min_length=1, max_length=5)


def keyword(goal):
    match = re.search(r'["“«]([^"”»\n]{1,60})["”»]', goal)
    return match[1] if match else ""


def required(scope: Scope):
    goal = scope.goal.casefold()
    literal = keyword(goal)
    # Tool permissions come from the explicit selection, never from the language model.
    if goal.count('"') > 2 or any(mark in goal for mark in '"“«') and not literal:
        raise Blocked("unsupported_objective")
    intent = goal.replace(literal, " ") if literal else goal
    if re.search(
        r"\b(deploy|delete|overwrite|send|upload|purchase|email|install|publish|execute|commit|push|pay|modify|rewrite|build|implement|run|rename|remove|fix|repair|edit|change|download|envoie\w*|supprim\w*|modifi\w*|installe|publie|achète|exécute|déploie|sift|mse7|ms7|بدل|مسح|صيفط|شري)\b",
        intent,
    ):
        raise Blocked("unsupported_effect")
    if not literal and not re.search(
        r"\b(inspect\w*|review|audit\w*|check|report|search|find|identify|list\w*|scan|prioriti\w*|analys\w*|analyze|examin\w*|problems?|issues?|summari[sz]e|brief|outline|résum\w*|resume|rapport|recherche\w*|cherch\w*|trouv\w*|vérifi\w*|problèmes?|priori[st]\w*|chouf|chof|9elleb|9lb|qelleb|lkhess|lkhss|werini|راجع|قلب|شوف|لخص|تقرير|وريني)\b",
        intent,
    ):
        raise Blocked("unsupported_objective")
    for pattern, kind in [
        (r"\bgmail\b", "gmail"),
        (r"\bgithub\b", "github"),
        (r"\b(calendar|calendrier|agenda)\b", "calendar"),
    ]:
        if (
            not scope.project
            and re.search(pattern, intent)
            and (not scope.source or scope.source.kind != kind)
        ):
            raise Blocked("missing_source")
    names = []
    if scope.project:
        if not literal and not re.search(
            r"\b(project|codebase|repo|repository|docs?|documentation|readme|files?|markdown|audit|issues?|problems?|projet|fichiers?|dépôt|code|problèmes?|mashrou3|proje|المشروع|مشروع|الملفات|المشاكل)\b",
            intent,
        ):
            raise Blocked("unsupported_objective")
        names.append("inspect")
        if not literal or re.search(r"\b(docs?|readme|documentation)\b", intent):
            names.append("docs")
        if (
            literal
            or not re.search(r"\b(docs?|documentation|readme)\b", intent)
            or re.search(r"issues?|problems?|audit|problèmes?|fixme|todo", intent)
        ):
            names.append("search")
    if scope.source:
        names.append("reference")
    if scope.tasks:
        names.append("tasks")
    if scope.memories:
        names.append("recall")
    if not names or (literal and not scope.project and not scope.source):
        raise Blocked("missing_source")
    return names


def allowed(scope):
    names = required(scope)
    return list(dict.fromkeys([*names, "docs", "search"])) if scope.project else names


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
    if not permitted <= seen or seen - set(allowed(scope)):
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
