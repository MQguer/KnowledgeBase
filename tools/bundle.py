#!/usr/bin/env python3
"""生成可复制安装的源文件包；包含卡片和评审事件，排除本地环境与生成页。"""
import argparse
import os
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED_ROOT = {'.git', '.venv', '.venv-pack', '.codegraph', '.changes', '__pycache__',
                 '.cache', 'generated', 'dist', 'build', '_local', 'node_modules'}


def bundle(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
        # Review baselines are needed even when the result was downloaded outside the library.
        for pattern in ('generated/review/*/manifest.json', 'generated/review/exports/*.json',
                        'generated/review/*/exports/*.json', 'generated/todo/exports/*.json'):
            for path in sorted(root.glob(pattern)):
                if path.is_file() and path.resolve() == path and path != output:
                    archive.write(path, path.relative_to(root))
        for current, dirs, files in os.walk(root):
            relative = Path(current).relative_to(root)
            excluded = EXCLUDED_ROOT if not relative.parts else set()
            if len(relative.parts) == 2 and relative.parts[0] == 'packs':
                excluded = {'generated'}
            dirs[:] = sorted(d for d in dirs if d not in excluded and not (Path(current) / d).is_symlink())
            for name in sorted(files):
                path = Path(current) / name
                if path.is_symlink() or path == output:
                    continue
                if name == '.DS_Store' or (not relative.parts and (name in ('repos.local.yaml', '.npmrc', '.env') or name.startswith('.env.'))):
                    continue
                archive.write(path, path.relative_to(root))
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', default=str(ROOT))
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    print(bundle(args.root, args.out))
