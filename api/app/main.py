from fastapi import FastAPI

from app.config import get_settings
from app.csrf import csrf_middleware
from app.routers import (
    auth,
    categories,
    categorization,
    dashboard,
    health,
    planning,
    pluggy,
    reports,
    transactions,
    webhooks,
)


def create_app() -> FastAPI:
    """Build the FastAPI application with every router mounted."""
    # The interactive docs only help while developing; in production they'd map the API.
    docs = not get_settings().is_production
    app = FastAPI(
        title="Lumen API",
        docs_url="/api/docs" if docs else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if docs else None,
    )
    app.middleware("http")(csrf_middleware)
    for module in (
        health,
        auth,
        categories,
        categorization,
        transactions,
        dashboard,
        planning,
        pluggy,
        reports,
        webhooks,
    ):
        app.include_router(module.router)
    return app


app = create_app()
