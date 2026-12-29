"""Input and output models for the issue API."""

from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, StringConstraints

Priority = Literal["low", "medium", "high"]
Status = Literal["OPEN", "IN_PROGRESS", "CLOSED"]


def trim_string(value):
    return value.strip() if isinstance(value, str) else value


Title = Annotated[
    str, StringConstraints(strict=True, min_length=3, max_length=120),
    BeforeValidator(trim_string),
]
Description = Annotated[str, StringConstraints(strict=True, max_length=2000)]


class IssueCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title
    description: Description = ""
    priority: Priority = "medium"


class IssueOut(BaseModel):
    id: int
    title: str
    description: str
    status: Status
    priority: Priority
    assignee_id: int | None
    created_at: str
