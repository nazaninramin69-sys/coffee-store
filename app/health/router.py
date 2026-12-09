from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core.config import Settings, get_settings

EXPECTED_SCHEMA_REVISION = "a8d1e4b7c903"

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/live", status_code=status.HTTP_200_OK)
def liveness_check() -> dict[str, str]:
    return {"status": "alive"}


@router.get("/ready", status_code=status.HTTP_200_OK)
def readiness_check(db: Session = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict[str, str]:
    try:
        db.execute(text("SELECT 1"))
        if settings.is_production:
            revisions = set(db.execute(text("SELECT version_num FROM alembic_version")).scalars())
            if revisions != {EXPECTED_SCHEMA_REVISION}:
                raise HTTPException(status_code=503, detail="Database schema is not ready")
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    return {"status": "ready", "database": "connected"}
