#!/usr/bin/env python3
"""Stage the npm package with the existing minimal skill builder."""
import argparse
from pathlib import Path
import shutil
import tempfile

from package_skill import build as build_skill

ROOT = Path(__file__).resolve().parents[1]


def build(output):
    target = Path(output).resolve() / 'package'
    if target == ROOT / 'npm':
        raise ValueError('输出目录不能覆盖 npm 源码')
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    for name in ('package.json', 'README.md', 'bin/kb-skill.cjs'):
        destination = target / name; destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / 'npm' / name, destination)
    shutil.copy2(ROOT / 'LICENSE', target / 'LICENSE')
    with tempfile.TemporaryDirectory(prefix='kb-npm-skill-') as tmp:
        skill, _ = build_skill(tmp)
        shutil.copytree(skill, target / 'skill')
    (target / 'bin/kb-skill.cjs').chmod(0o755)
    return target


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', default=str(ROOT / '_local/build/npm'))
    args = parser.parse_args()
    print(build(args.out))
