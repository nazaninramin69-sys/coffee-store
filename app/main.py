from fastapi import FastAPI

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.health.router import router as health_router

settings = get_settings()
configure_logging(settings.app_env)

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    debug=settings.debug,
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
)
app.include_router(health_router)
app.include_router(api_router, prefix=settings.api_v1_prefix)
