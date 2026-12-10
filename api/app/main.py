import logging
from typing import Annotated, Literal

from fastapi import Depends, FastAPI
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import get_session

logger = logging.getLogger(__name__)


class HealthResponse(BaseModel):
    """Liveness payload returned by the health endpoint."""

    status: Literal["ok", "degraded"]
    database: Literal["ok", "unavailable"]


def create_app() -> FastAPI:
    """Build the FastAPI application with every router mounted."""
    app = FastAPI(title="Lumen API", docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.add_api_route("/api/health", health, methods=["GET"], response_model=HealthResponse)
    return app


def health(session: Annotated[Session, Depends(get_session)]) -> HealthResponse:
    """Report whether the API is up and the database answers."""
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.exception("Database health check failed")
        return HealthResponse(status="degraded", database="unavailable")
    return HealthResponse(status="ok", database="ok")


app = create_app()
