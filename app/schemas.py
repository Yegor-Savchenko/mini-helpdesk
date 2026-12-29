"""Input and output models for the issue API."""

from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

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


UserId = Annotated[int, Field(strict=True, ge=1, le=2)]


class IssuePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Defaults are only sentinels for omitted fields; explicit null is invalid
    # for non-nullable annotations. Only model_fields_set is used for writes.
    title: Title = Field(default=None)
    description: Description = Field(default=None)
    priority: Priority = Field(default=None)
    assignee_id: UserId | None = None

    @model_validator(mode="after")
    def require_changes(self):
        if not self.model_fields_set:
            raise ValueError("Передайте хоча б одне поле для оновлення")
        return self


class StatusPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Status


CommentText = Annotated[
    str, StringConstraints(strict=True, min_length=1, max_length=1000),
    BeforeValidator(trim_string),
]


class CommentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    author_id: UserId
    text: CommentText


class CommentOut(BaseModel):
    id: int
    issue_id: int
    author_id: int
    text: str
    created_at: str
