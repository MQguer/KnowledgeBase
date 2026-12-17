#!/usr/bin/env python3
"""Run the project's checks using the current Python environment."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CHECKS = (
    'tools/kb/learning_test.py', 'tools/bench/journey.py',
    'tools/kb/preanalysis_test.py', 'tools/kb/prd_test.py',
    'tools/kb/aggregate_test.py', 'tools/kb/sustainability_test.py',
    'tools/kb/workbench_test.py', 'tools/kb/rework_test.py',
    'tools/kb/regression.py', 'tools/kb/selftest.py',
    'tools/card-viewer/smoke.py', 'tools/skill_test.py',
    'tools/npm_test.py', 'tools/repository_test.py',
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser', action='store_true', help='Also check real Chrome/Chromium layout and export fallback')
    args = parser.parse_args()
    scripts = CHECKS + (('tools/browser_test.py',) if args.browser else ())
    # Use Git itself for disposable fixtures. Desktop shims can keep writing
    # auxiliary logs to a deleted temporary repository after a test exits.
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    executables = Path(subprocess.check_output(['git', '--exec-path'], text=True).strip())
    if (executables / 'git').is_file():
        env['PATH'] = str(executables) + os.pathsep + env.get('PATH', '')
    for script in scripts:
        print('\nChecking ' + script, flush=True)
        result = subprocess.run([sys.executable, str(ROOT / script)], cwd=ROOT,
                                env=env)
        if result.returncode:
            return result.returncode
    print('\nAll checks passed.', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
