import json
import logging
from datetime import datetime, timezone


class JsonFormatter(logging.Formatter):
    def format(self, record):
        data = {"timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
                "level": record.levelname, "logger": record.name, "message": record.getMessage()}
        for key in ("request_id", "method", "route", "status_code", "duration_ms", "error_type"):
            if hasattr(record, key):
                data[key] = getattr(record, key)
        return json.dumps(data, ensure_ascii=False)


def configure_logging(environment: str, *, json_output: bool = False) -> None:
    production = environment.strip().lower() in {"production", "prod"}
    level = logging.DEBUG if environment == "development" else logging.INFO
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter() if json_output or production else logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s %(message)s"))
    logging.basicConfig(level=level, handlers=[handler])
    if production:
        for name in ("httpx", "httpcore", "sqlalchemy.engine", "uvicorn.access"):
            logging.getLogger(name).setLevel(logging.WARNING)
