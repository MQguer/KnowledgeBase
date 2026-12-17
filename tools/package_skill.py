#!/usr/bin/env python3
"""Build a self-contained skill from an explicit runtime allowlist."""
import argparse
from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def build(output, wheels=None):
    output = Path(output).resolve()
    target = output / 'knowledge-base'
    if target == ROOT / 'skills/knowledge-base':
        raise ValueError('输出目录不能覆盖 Skill 源码')
    if target.exists():
        shutil.rmtree(target)
    source = ROOT / 'skills/knowledge-base'
    for name in ('SKILL.md', 'agents/openai.yaml', 'scripts/kb.py', 'assets/templates/card.md'):
        dest = target / name; dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / name, dest)
    shutil.copy2(ROOT / 'LICENSE', target / 'LICENSE')
    for path in sorted((source / 'references').glob('*.md')):
        dest = target / 'references' / path.name; dest.parent.mkdir(exist_ok=True)
        shutil.copy2(path, dest)
    shutil.copytree(source / 'assets/templates', target / 'assets/templates', dirs_exist_ok=True)
    runtime = target / 'scripts/runtime'
    files = [ROOT / 'requirements.txt', ROOT / 'core/schema/card.schema.yaml',
             ROOT / 'core/lint/rules.yaml', ROOT / 'tools/card-viewer/build.py',
             ROOT / 'tools/bundle.py']
    files.extend(sorted((ROOT / 'tools/kb/kbcli').glob('*.py')))
    for path in files:
        dest = runtime / path.relative_to(ROOT); dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, dest)
    if wheels:
        packages = sorted(Path(wheels).glob('*.whl'))
        if not packages:
            raise ValueError('没有找到 .whl 依赖包')
        (target / 'wheels').mkdir()
        for wheel in packages:
            shutil.copy2(wheel, target / 'wheels' / wheel.name)
    archive = output / ('knowledge-base.offline.zip' if wheels else 'knowledge-base.skill.zip')
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as z:
        for path in sorted(target.rglob('*')):
            if path.is_file():
                z.write(path, path.relative_to(output))
    return target, archive


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', default=str(ROOT / '_local/build/skills'))
    parser.add_argument('--wheels', type=Path, help='可选，打入为目标系统预下载的运行依赖')
    args = parser.parse_args()
    for path in build(args.out, args.wheels):
        print(path)
