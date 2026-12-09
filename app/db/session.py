from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

settings = get_settings()
def create_database_engine(config):
    options = {"pool_pre_ping": True, "hide_parameters": True}
    if make_url(config.database_url).get_backend_name() == "postgresql":
        options.update(pool_size=config.db_pool_size, max_overflow=config.db_max_overflow,
                       pool_timeout=config.db_pool_timeout_seconds,
                       pool_recycle=config.db_pool_recycle_seconds,
                       connect_args={"connect_timeout": config.db_connect_timeout_seconds})
    return create_engine(config.database_url, **options)


settings.validate_deployment()
engine = create_database_engine(settings)
SessionLocal = sessionmaker(
    bind=engine,
    class_=Session,
    autoflush=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
