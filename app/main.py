"""Application factory and local startup."""

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from app.database import initialize
from app.routes import router
from app.triage import TriageService

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "app.db"


def create_app(db_path=DEFAULT_DB, *, provider_mode=None, algorithm=None, provider=None):
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        initialize(application.state.db_path)
        yield

    application = FastAPI(title="Mini HelpDesk", lifespan=lifespan)
    application.state.db_path = Path(db_path)
    application.state.triage = TriageService(
        provider_mode=provider_mode if provider_mode is not None else os.getenv("TRIAGE_PROVIDER", "disabled"),
        algorithm=algorithm if algorithm is not None else os.getenv("TRIAGE_ALGORITHM", "base"),
        provider=provider,
    )
    application.include_router(router)
    return application


app = create_app()
