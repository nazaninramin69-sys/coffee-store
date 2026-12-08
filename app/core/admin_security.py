import secrets
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status

from app.core.config import Settings, get_settings


def require_admin_api_key(
    supplied_key: Annotated[str | None, Header(alias="X-Admin-API-Key")] = None,
    settings: Settings = Depends(get_settings),
) -> None:
    """Temporary bootstrap protection for local admin APIs.

    This is deliberately not a replacement for end-user authentication/RBAC.
    Configure a long random key outside source control. The admin API remains
    unavailable when no key is configured.
    """
    configured_key = settings.admin_api_key
    if not configured_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Admin API is disabled: ADMIN_API_KEY is not configured",
        )
    if supplied_key is None or not secrets.compare_digest(supplied_key, configured_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid admin API key",
            headers={"WWW-Authenticate": "ApiKey"},
        )
