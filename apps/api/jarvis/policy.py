"""The model may propose a typed command. Only an explicit owner command grants scope."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, RootModel


class Skill(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Reminder(Skill):
    skill: Literal["task.create"]
    title: str = Field(min_length=1, max_length=300)
    due: str = Field(min_length=10, max_length=64)


class ListTasks(Skill):
    skill: Literal["task.list"]
    today: bool = False


class Help(Skill):
    skill: Literal["help"]


Command = Reminder | ListTasks | Help


class Intent(RootModel[Command]):
    pass


def authorize(name: str, arguments: dict) -> Command:
    if "skill" in arguments:
        raise ValueError("Unexpected skill override")
    return Intent.model_validate({"skill": name, **arguments}).root
