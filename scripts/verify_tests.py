"""Run the complete release suite, failing on skipped or missing tests."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
MINIMUM_RELEASE_TESTS = 139


def verify_report(path):
    cases = list(ET.parse(path).getroot().iter('testcase'))
    skipped = sum(case.find('skipped') is not None for case in cases)
    failed = sum(case.find('failure') is not None or case.find('error') is not None for case in cases)
    if len(cases) < MINIMUM_RELEASE_TESTS or skipped or failed:
        raise SystemExit(f'Release verification failed: {len(cases)} cases, {skipped} skipped, {failed} failed/errors')
    print(f'Release test gate: {len(cases)} passed, 0 skipped, 0 failed.', flush=True)


def main():
    env = os.environ.copy()
    env['COFFEE_PG_TEST'] = '1'
    with tempfile.TemporaryDirectory(prefix='coffee-release-') as tmp:
        report = Path(tmp) / 'pytest.xml'
        subprocess.run([sys.executable, '-m', 'pytest', '-q', f'--junitxml={report}'], cwd=ROOT, env=env, check=True)
        verify_report(report)


if __name__ == '__main__':
    try:
        main()
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f'Test command failed (exit {exc.returncode}); do not publish.') from exc
