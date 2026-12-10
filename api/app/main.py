from fastapi import FastAPI

from app.csrf import csrf_middleware
from app.routers import auth, categories, dashboard, health, transactions


def create_app() -> FastAPI:
    """Build the FastAPI application with every router mounted."""
    app = FastAPI(title="Lumen API", docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.middleware("http")(csrf_middleware)
    for module in (health, auth, categories, transactions, dashboard):
        app.include_router(module.router)
    return app


app = create_app()
