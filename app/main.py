"""Application factory and local startup."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from app.database import initialize
from app.routes import router

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "app.db"


def create_app(db_path=DEFAULT_DB):
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        initialize(application.state.db_path)
        yield

    application = FastAPI(title="Mini HelpDesk", lifespan=lifespan)
    application.state.db_path = Path(db_path)
    application.include_router(router)
    return application


app = create_app()
