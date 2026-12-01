#!/usr/bin/env bash
# 构建 KB Card Viewer.app + dmg（未签名）
# 用法：PYTHON=/path/to/python bash build_macos.sh
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="${PYTHON:-python3}"
ROOT="$(cd "$HERE/../../.." && pwd)"
OUT="$ROOT/_local/build/card-viewer"

if ! "$PY" - <<'PYCHK'
import sys
try:
    import PyInstaller, yaml  # noqa
except Exception as e:
    sys.stderr.write('缺少依赖：%s\n' % e)
    sys.exit(2)
PYCHK
then
  echo "请先安装依赖：$PY -m pip install pyinstaller pyyaml" >&2
  exit 2
fi

cd "$HERE"
# 沙箱/受限环境下避免写入 ~/Library
mkdir -p "$OUT/.cache"
export PYINSTALLER_CONFIG_DIR="$OUT/.cache/pyinstaller"
rm -rf "$OUT/build" "$OUT/dist"
"$PY" -m PyInstaller --clean --noconfirm --distpath "$OUT/dist" --workpath "$OUT/build" cardview.spec
APP="$OUT/dist/KB Card Viewer.app"
ZIP="$OUT/dist/KB-Card-Viewer-0.2.0-unsigned.app.zip"
DMG="$OUT/dist/KB-Card-Viewer-0.2.0-unsigned.dmg"

# 1) 必产：zip（跨环境可用）
ditto -c -k --sequesterRsrc --keepParent "$APP" "$ZIP"

# 2) 选产：dmg（部分环境禁止 hdiutil 挂载，失败不阻塞）
if hdiutil create -volname "KB Card Viewer" -srcfolder "$APP" -ov -format UDZO "$DMG" >/dev/null 2>&1; then
  echo "DMG 已生成：$DMG"
else
  echo "WARN: 当前环境无法生成 dmg（hdiutil 不可用），已产出 zip 安装包。"
fi

# 3) 清理中间产物（KEEP_WORK=1 可保留，便于排错）
if [ "${KEEP_WORK:-0}" != "1" ]; then
  rm -rf "$OUT/build" "$OUT/dist/cardview" "$OUT/.cache"
fi

echo "构建完成："
ls -lh "$OUT/dist" | sed 's/^/  /'
echo "未签名：首次打开请右键 → 打开；如被隔离可执行：xattr -dr com.apple.quarantine \"$APP\""
