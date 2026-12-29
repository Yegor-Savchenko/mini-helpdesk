"""HTTP routes; business routes will be added by vertical slice."""

from fastapi import APIRouter, Request

from app.database import list_users

router = APIRouter()


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/users")
def users(request: Request):
    return list_users(request.app.state.db_path)
