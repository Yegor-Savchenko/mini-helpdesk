"""HTTP routes for health, users and issue creation/reading."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Request

from app.database import list_users
from app.schemas import IssueCreate, IssueOut
from app.services import create_issue, get_issue, list_issues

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
def issues(request: Request):
    return list_issues(request.app.state.db_path)


@router.get("/issues/{id}", response_model=IssueOut)
def issue(id: IssueId, request: Request):
    result = get_issue(request.app.state.db_path, id)
    if result is None:
        raise HTTPException(status_code=404, detail="Заявку не знайдено")
    return result
