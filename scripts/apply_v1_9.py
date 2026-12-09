"""Local V1.9 verification. No DDL or data migrations are needed in this release."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TARGET_REV = "a8d1e4b7c903"


def run(*args, capture=False, env=None):
    proc = subprocess.run([sys.executable, *args], cwd=ROOT, env=env, check=True,
                          text=True, stdout=subprocess.PIPE if capture else None)
    if capture:
        print(proc.stdout, end="", flush=True)
        return proc.stdout


def revisions(output):
    return {line.split()[0] for line in output.splitlines() if line.strip()}


def main():
    run("-m", "pip", "install", "-r", "requirements.txt")
    # Validate that this is a local development rollout, not a production database.
    from dotenv import dotenv_values
    from sqlalchemy.engine import make_url
    config = dotenv_values(ROOT / ".env")
    raw = os.getenv("DATABASE_URL") or config.get("DATABASE_URL")
    if not raw:
        raise SystemExit("Configure DATABASE_URL in .env")
    url = make_url(raw)
    env_name = os.getenv("APP_ENV") or config.get("APP_ENV") or "development"
    if (url.get_backend_name() != "postgresql" or url.database != "coffee_store" or
            url.host not in {"localhost", "127.0.0.1", "::1"} or
            env_name.strip().lower() not in {"development", "dev", "test"}):
        raise SystemExit("This helper is only for a local development PostgreSQL coffee_store database")
    if revisions(run("-m", "alembic", "heads", capture=True)) != {TARGET_REV}:
        raise SystemExit("Unexpected Alembic head; extract the correct V1.9 package")
    if revisions(run("-m", "alembic", "current", capture=True)) != {TARGET_REV}:
        raise SystemExit("Database is not at V1.8 head; stop and inspect before continuing")
    run("-m", "alembic", "check")
    run("-m", "compileall", "-q", "app", "scripts")
    env = os.environ.copy()
    env["COFFEE_PG_TEST"] = "1"
    run("-m", "pytest", "-q", env=env)
    print("V1.9 local checks completed. Confirm pytest pass/skip totals; Docker/CI are separate.", flush=True)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"Stopped after a failed command (exit {exc.returncode}). Do not publish until resolved.") from exc
