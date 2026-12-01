#!/usr/bin/env bash
# 只在当前知识基座创建虚拟环境，不修改全局 Python。
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
"${PYTHON:-python3}" -m venv "$ROOT/.venv"
"$ROOT/.venv/bin/python" -m pip install -r "$ROOT/requirements.txt"
"$ROOT/.venv/bin/python" "$ROOT/skills/knowledge-base/scripts/kb.py" --help
echo "依赖已安装。创建空库：./kb --root ./knowledge init"
