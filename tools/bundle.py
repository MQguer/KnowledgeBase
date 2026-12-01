#!/usr/bin/env python3
"""生成可复制安装的源文件包；包含卡片和评审事件，排除本地环境与生成页。"""
import argparse
import os
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED = {'.git', '.venv', '.venv-pack', '.codegraph', '.changes', '__pycache__',
            '.cache', 'generated', 'dist', 'build', '_local', 'node_modules'}


def bundle(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
        for current, dirs, files in os.walk(root):
            dirs[:] = sorted(d for d in dirs if d not in EXCLUDED and not (Path(current) / d).is_symlink())
            for name in sorted(files):
                path = Path(current) / name
                if path.is_symlink() or path == output:
                    continue
                if name in ('repos.local.yaml', '.DS_Store', '.npmrc', '.env') or name.startswith('.env.') or path.suffix in ('.pyc', '.zip', '.dmg'):
                    continue
                archive.write(path, path.relative_to(root))
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', default=str(ROOT))
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    print(bundle(args.root, args.out))
