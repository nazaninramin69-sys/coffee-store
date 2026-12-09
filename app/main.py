from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.http import install_http_controls
from app.core.logging import configure_logging
from app.health.router import router as health_router


def create_app(settings=None):
    explicit_settings = settings is not None
    settings = settings or get_settings()
    settings.validate_deployment()
    configure_logging(settings.app_env, json_output=settings.log_json)
    docs_enabled = settings.debug and not settings.is_production
    application = FastAPI(title=settings.app_name, version="1.9.0", debug=False,
                          docs_url="/docs" if docs_enabled else None,
                          redoc_url="/redoc" if docs_enabled else None,
                          openapi_url="/openapi.json" if docs_enabled else None)
    if explicit_settings:
        application.dependency_overrides[get_settings] = lambda: settings
    if settings.cors_origins:
        application.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
                                   allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
                                   allow_headers=["Authorization", "Content-Type"],
                                   expose_headers=["X-Request-ID", "Retry-After"], allow_credentials=False)
    if settings.allowed_hosts:
        application.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts, www_redirect=False)
    install_http_controls(application, settings)
    application.include_router(health_router)
    application.include_router(api_router, prefix=settings.api_v1_prefix)
    return application


app = create_app()
