"""One mission grant funds one structured planning request, never a model-driven tool call."""

import json
import time

from pydantic import ValidationError

from jarvis import agent_planner as planner
from jarvis import cloud, gemini_probe, integrations, quota
from jarvis.agent_files import Blocked
from jarvis.db import connect, event

MAX_OUTPUT = 512


def bind(db, scope):
    row = integrations.row(db)
    if row["state"] != "active" or not integrations.current(row):
        raise Blocked("provider_offline")
    return scope.model_copy(
        update={"slot": row["ref"], "verified": row["verified"], "model": row["model"]}
    )


def credentials(db, scope):
    if bind(db, scope) != scope:
        raise Blocked("verification_changed")
    model, key, limits = integrations.authorized(db)
    if model != scope.model or not key:
        raise Blocked("provider_offline")
    return key, limits


def request(scope):
    required = planner.required(scope)
    allowed = list(dict.fromkeys([*required, "docs", "search"]))
    tool = {"type": "string", "enum": allowed}
    action = {
        "type": "object",
        "properties": {
            "tool": tool,
            "after": {"type": "array", "items": tool},
            "effort": {"type": "integer", "minimum": 1, "maximum": 4},
        },
        "required": ["tool", "after", "effort"],
        "additionalProperties": False,
    }
    schema = {
        "type": "object",
        "properties": {
            "version": {"type": "integer", "enum": [1]},
            "steps": {"type": "array", "items": action, "minItems": 1, "maxItems": 5},
        },
        "required": ["version", "steps"],
        "additionalProperties": False,
    }
    prompt = json.dumps(
        {
            "instruction": "Plan a local Markdown project review. Use each required tool once, optional tools only if relevant. Order prerequisites first. After lists earlier dependencies only. Parallel reads use []. Effort is 1-4. No paths or arguments. Validation and delivery are automatic.",
            "goal": scope.goal,
            "required": required,
        },
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return prompt, schema


def plan(token, scope):
    from jarvis.agent import active, authorized

    prompt, schema = request(scope)
    budget = (
        len(prompt.encode())
        + len(json.dumps(schema, separators=(",", ":")).encode())
        + MAX_OUTPUT
        + 64
    )
    with connect() as db:
        current = active(db, token)
        if not current:
            raise Blocked("cancelled")
        row, _ = authorized(db, current[1])
        if row["dispatched"]:
            raise Blocked("plan_already_requested")
        _, limits = credentials(db, scope)
    try:
        attempt = quota.reserve(scope.model, budget=budget, limits=limits)
    except quota.LimitReached as exc:
        raise Blocked(str(exc)) from None
    started = time.monotonic()
    reported = None
    status = "provider_unavailable"
    try:
        with connect() as db:
            db.execute("BEGIN IMMEDIATE")
            current = active(db, token)
            if not current:
                raise Blocked("cancelled")
            step, m = current
            grant, approved = authorized(db, m)
            if approved != scope or grant["dispatched"] or step["tool"] != "plan":
                raise Blocked("plan_already_requested")
            key, _ = credentials(db, scope)
            db.execute(
                "UPDATE agent_grants SET dispatched=? WHERE mission=?", (time.time(), m["id"])
            )
            event(db, "mission.planning_request", m["id"])
        text, reported = cloud.generate(
            scope.model, prompt, key, schema=schema, max_tokens=MAX_OUTPUT
        )
        if not text or len(text) > 3500 or key in text:
            raise Blocked("malformed_plan")
        result = planner.validate(scope, planner.Blueprint.model_validate_json(text))
        status = "planned"
        return result
    except ValidationError:
        status = "malformed_plan"
    except Blocked as exc:
        status = str(exc)
    except cloud.ProviderError as exc:
        if str(exc) in {*gemini_probe.STATUS.values(), "transport_error"}:
            status = str(exc)
    except ImportError:
        status = "optional_sdk_missing"
    except Exception:  # noqa: BLE001 - do not return SDK exception text
        status = "provider_unavailable"
    finally:
        quota.record(attempt, status, round((time.monotonic() - started) * 1000), reported)
    raise Blocked(status)
