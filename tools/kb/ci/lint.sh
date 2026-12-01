#!/usr/bin/env bash
# Knowledge CI: point KB_ROOT at the data directory.
set -euo pipefail
CODE_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
ROOT="${KB_ROOT:-$CODE_ROOT}"
PY="${PYTHON:-$CODE_ROOT/.venv/bin/python}"
if [ ! -d "$ROOT/packs" ]; then
  echo '请设置 KB_ROOT 指向知识目录；源码仓库不包含业务知识。' >&2
  exit 2
fi
"$PY" "$CODE_ROOT/tools/kb/kb.py" --root "$ROOT" lint --index --no-symbols "$@"
