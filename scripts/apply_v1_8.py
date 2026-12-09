"""Local V1.8 rollout: revision guard, backup, migrate, verify, test with PostgreSQL."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE_REV = "f7c9e1a4b632"
TARGET_REV = "a8d1e4b7c903"


def run(*args, capture=False, env=None):
    proc = subprocess.run([sys.executable, *args], cwd=ROOT, env=env,
                          check=True, text=True, stdout=subprocess.PIPE if capture else None)
    if capture:
        print(proc.stdout, end="", flush=True)
        return proc.stdout


def revisions(output):
    return {line.split()[0] for line in output.splitlines() if line.strip()}


def main():
    run("-m", "pip", "install", "-r", "requirements.txt")
    # The backup helper validates that DATABASE_URL points to PostgreSQL coffee_store.
    if revisions(run("-m", "alembic", "heads", capture=True)) != {TARGET_REV}:
        raise SystemExit("Unexpected Alembic head; extract the correct V1.8 package")
    if revisions(run("-m", "alembic", "current", capture=True)) not in ({BASE_REV}, {TARGET_REV}):
        raise SystemExit("Unexpected database revision; stop and inspect before migrating")
    run("scripts/backup_database.py")
    run("-m", "alembic", "upgrade", "head")
    if revisions(run("-m", "alembic", "current", capture=True)) != {TARGET_REV}:
        raise SystemExit("Database is not at V1.8 head")
    run("-m", "alembic", "check")
    env = os.environ.copy()
    env["COFFEE_PG_TEST"] = "1"
    run("-m", "pytest", "-q", env=env)
    print("V1.8 rollout checks completed. Verify the pytest pass/skip totals above.", flush=True)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"Stopped after a failed command (exit {exc.returncode}). Do not publish until resolved.") from exc
