"""Create and list-check a PostgreSQL custom archive outside the repository."""
import os
import shutil
import subprocess
import sys
from datetime import datetime
from getpass import getpass
from pathlib import Path

from sqlalchemy.engine import make_url
from dotenv import dotenv_values


def main():
    root = Path(__file__).resolve().parents[1]
    raw = os.getenv("DATABASE_URL") or dotenv_values(root / ".env").get("DATABASE_URL")
    if not raw:
        raise SystemExit("DATABASE_URL is not configured")
    url = make_url(raw)
    if url.get_backend_name() != "postgresql" or url.database != "coffee_store":
        raise SystemExit("Expected PostgreSQL coffee_store database")
    bin_dir = Path(os.getenv("POSTGRES_BIN", r"C:\Program Files\PostgreSQL\18\bin"))
    def executable(name):
        path = bin_dir / (name + (".exe" if os.name == "nt" else ""))
        found = str(path) if path.is_file() else shutil.which(name)
        if not found:
            raise SystemExit(f"{name} not found; configure POSTGRES_BIN")
        return found
    backup_dir = root.parent / "coffee_store_backups"
    backup_dir.mkdir(exist_ok=True)
    file = backup_dir / f"coffee_store_{datetime.now():%Y%m%d_%H%M%S_%f}.dump"
    env = os.environ.copy()
    env["PGPASSWORD"] = url.password or getpass("PostgreSQL password: ")
    # Match the configured database. This local reference project uses host/port/user/password.
    args = [executable("pg_dump"), "-h", url.host or "localhost", "-p", str(url.port or 5432),
            "-U", url.username or "postgres", "-d", url.database, "-Fc", "-w", "-f", str(file)]
    try:
        subprocess.run(args, env=env, check=True)
        subprocess.run([executable("pg_restore"), "--list", str(file)], stdout=subprocess.DEVNULL, check=True)
        if file.stat().st_size == 0:
            raise RuntimeError("Archive is empty")
    except Exception:
        if file.exists():
            file.unlink()
        raise
    print(f"Backup archive readable: {file} ({file.stat().st_size} bytes)")
    print("Archive list check is not a full restore test.")


if __name__ == "__main__":
    main()
