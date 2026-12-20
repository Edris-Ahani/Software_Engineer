"""FastAPI application factory wiring middleware, exceptions, DB, and routers."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI

from app.config import AppSettings
from app.database import Base, create_db_engine, create_session_factory
from app.exceptions import register_exception_handlers
from app.middleware import RequestContextMiddleware
from app.routers import auth, health, projects, tasks


def create_app(
    database_url: str | None = None,
    settings: AppSettings | None = None,
) -> FastAPI:
    """Build an isolated, fully wired FastAPI application instance."""
    active_settings = settings or AppSettings.from_env()
    if database_url is not None:
        active_settings = active_settings.model_copy(update={"database_url": database_url})

    engine = create_db_engine(active_settings.database_url)
    session_factory = create_session_factory(engine)

    # Ensure ORM tables are registered and created cleanly.
    import app.models  # noqa: F401

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        Base.metadata.create_all(bind=application.state.engine)
        try:
            yield
        finally:
            application.state.engine.dispose()

    application = FastAPI(
        title=active_settings.app_name,
        version="1.0.0",
        description="Clean Architecture Task Management API built with FastAPI & SQLAlchemy 2.0.",
        lifespan=lifespan,
    )
    application.state.settings = active_settings
    application.state.engine = engine
    application.state.session_factory = session_factory

    application.add_middleware(RequestContextMiddleware)
    register_exception_handlers(application)

    application.include_router(health.router)
    application.include_router(auth.router)
    application.include_router(projects.router)
    application.include_router(tasks.router)

    return application


app = create_app()
