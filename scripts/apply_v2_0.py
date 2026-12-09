"""Final reference release verification for local PostgreSQL; no schema upgrade."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TARGET_REV = 'a8d1e4b7c903'


def run(*args, capture=False):
    result = subprocess.run([sys.executable, *args], cwd=ROOT, check=True,
                            text=True, stdout=subprocess.PIPE if capture else None)
    if capture:
        print(result.stdout, end='', flush=True)
        return result.stdout


def revisions(output):
    return {line.split()[0] for line in output.splitlines() if line.strip()}


def main():
    run('-m', 'pip', 'install', '-r', 'requirements.txt')
    run('-m', 'pip', 'check')
    from dotenv import dotenv_values
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url
    config = dotenv_values(ROOT / '.env')
    raw = os.getenv('DATABASE_URL') or config.get('DATABASE_URL')
    if not raw:
        raise SystemExit('Configure DATABASE_URL in .env')
    url = make_url(raw)
    env = os.getenv('APP_ENV') or config.get('APP_ENV') or 'development'
    if (url.get_backend_name() != 'postgresql' or url.database != 'coffee_store' or
            url.host not in {'localhost', '127.0.0.1', '::1'} or
            env.strip().lower() not in {'development', 'dev', 'test'}):
        raise SystemExit('This helper is only for local development PostgreSQL coffee_store')
    if revisions(run('-m', 'alembic', 'heads', capture=True)) != {TARGET_REV}:
        raise SystemExit('Unexpected source migration head; extract the correct V2.0 package')
    if revisions(run('-m', 'alembic', 'current', capture=True)) != {TARGET_REV}:
        raise SystemExit('Database not at V1.8/V1.9 head; do not continue until resolved')
    run('-m', 'alembic', 'check')
    run('-m', 'compileall', '-q', 'app', 'scripts')
    # Report only aggregate legacy identity counts; never print account identifiers.
    engine = create_engine(raw, hide_parameters=True)
    try:
        with engine.connect() as conn:
            dual, verified = conn.execute(text('''SELECT
                count(*) FILTER (WHERE email IS NOT NULL AND phone IS NOT NULL),
                count(*) FILTER (WHERE phone_verified_at IS NOT NULL)
                FROM users''')).one()
        print(f'Legacy dual-identity accounts: {dual}; existing verified phone accounts: {verified}', flush=True)
        if dual or verified:
            print('Review existing phone identity ownership before any public deployment; see release guide.', flush=True)
    finally:
        engine.dispose()
    run('scripts/verify_tests.py')
    print('V2.0 local release checks completed. Confirm CI separately; not a live payment/SMS deployment.', flush=True)


if __name__ == '__main__':
    try:
        main()
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f'Stopped after a failed command (exit {exc.returncode}). Do not publish until resolved.') from exc
