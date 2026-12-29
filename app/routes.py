"""HTTP routes for health, users and issue creation/reading."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Request

from app.database import list_users
from app.schemas import (
    CommentCreate,
    CommentOut,
    IssueCreate,
    IssueOut,
    IssuePatch,
    Priority,
    Status,
    StatusPatch,
)
from app.services import (
    IssueConflict,
    IssueNotFound,
    UnknownAssignee,
    UnknownAuthor,
    create_comment,
    create_issue,
    get_issue,
    list_comments,
    list_issues,
    patch_issue,
    patch_status,
)
from app.triage import TriageResponse

router = APIRouter()
IssueId = Annotated[int, Path(gt=0)]


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/users")
def users(request: Request):
    return list_users(request.app.state.db_path)


@router.post("/issues", status_code=201, response_model=IssueOut)
def post_issue(data: IssueCreate, request: Request):
    return create_issue(request.app.state.db_path, data)


@router.get("/issues", response_model=list[IssueOut])
def issues(request: Request, status: Status | None = None, priority: Priority | None = None):
    return list_issues(request.app.state.db_path, status, priority)


@router.get("/issues/{id}", response_model=IssueOut)
def issue(id: IssueId, request: Request):
    result = get_issue(request.app.state.db_path, id)
    if result is None:
        raise HTTPException(status_code=404, detail="Заявку не знайдено")
    return result


@router.patch("/issues/{id}", response_model=IssueOut)
def update_issue(id: IssueId, data: IssuePatch, request: Request):
    try:
        return patch_issue(request.app.state.db_path, id, data)
    except UnknownAssignee as exc:
        raise HTTPException(status_code=422, detail=[{
            "loc": ["body", "assignee_id"], "msg": str(exc), "type": "value_error",
        }]) from exc
    except IssueNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except IssueConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.patch("/issues/{id}/status", response_model=IssueOut)
def update_status(id: IssueId, data: StatusPatch, request: Request):
    try:
        return patch_status(request.app.state.db_path, id, data)
    except IssueNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except IssueConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/issues/{id}/comments", status_code=201, response_model=CommentOut)
def post_comment(id: IssueId, data: CommentCreate, request: Request):
    try:
        return create_comment(request.app.state.db_path, id, data)
    except UnknownAuthor as exc:
        raise HTTPException(status_code=422, detail=[{
            "loc": ["body", "author_id"], "msg": str(exc), "type": "value_error",
        }]) from exc
    except IssueNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/issues/{id}/comments", response_model=list[CommentOut])
def comments(id: IssueId, request: Request):
    try:
        return list_comments(request.app.state.db_path, id)
    except IssueNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/issues/{id}/triage", response_model=TriageResponse)
def triage_issue(id: IssueId, request: Request):
    issue = get_issue(request.app.state.db_path, id)
    if issue is None:
        raise HTTPException(status_code=404, detail="Заявку не знайдено")
    return request.app.state.triage.run(id, issue["title"], issue["description"]).response
