#!/usr/bin/env python3
"""Optional release helper: prepare or check CPython wheels for disconnected teams."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
PLATFORMS = ('macosx_11_0_arm64', 'macosx_11_0_x86_64', 'win_amd64', 'manylinux2014_x86_64')
PYTHONS = ('3.9', '3.10', '3.11', '3.12', '3.13', '3.14')


def run(folder, platform, version, fetch):
    tag = version.replace('.', '')
    command = [sys.executable, '-m', 'pip', 'download', '--no-input', '--disable-pip-version-check',
               '--only-binary=:all:', '--platform', platform, '--python-version', version,
               '--implementation', 'cp', '--abi', 'cp' + tag, '-r', str(ROOT/'requirements.txt')]
    # pip evaluates some conditional requirements against the running interpreter.
    if int(version.split('.')[1]) < 13:
        command.append('typing-extensions>=4.6')
    with tempfile.TemporaryDirectory() as tmp:
        if fetch:
            command += ['--index-url', 'https://pypi.org/simple', '--dest', str(folder)]
        else:
            command += ['--no-index', '--find-links', str(folder), '--dest', tmp]
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if result.returncode:
            print(result.stdout[-1200:])
            return False
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--platform', action='append', help='pip platform tag, repeatable')
    parser.add_argument('--python', action='append', help='Python minor version, repeatable')
    parser.add_argument('--fetch', action='store_true', help='download missing wheels from PyPI first')
    args = parser.parse_args()
    failed, total = [], 0
    for version in args.python or PYTHONS:
        for platform in args.platform or PLATFORMS:
            total += 1
            ok = (not args.fetch or run(args.folder, platform, version, True)) and run(args.folder, platform, version, False)
            print(platform, version, 'resolved offline' if ok else 'failed', flush=True)
            if not ok:
                failed.append((platform, version))
    print('Resolved', total-len(failed), '/', total, 'target combinations. Runtime checks are separate.')
    return int(bool(failed))


if __name__ == '__main__':
    sys.exit(main())
