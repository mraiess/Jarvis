"""Only local reversible skills are available in the prototype."""

from pydantic import BaseModel, ConfigDict, Field


class TaskArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=300)
    due: str


def authorize(name: str, arguments: dict) -> TaskArgs:
    if name != "task.create":
        raise ValueError("Unknown or disallowed skill")
    return TaskArgs.model_validate(arguments)
