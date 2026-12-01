# 可选 macOS 查看器

推荐使用根目录 ./kb --root /path/to/knowledge view --open。需要无需 Python 的双击入口时，可构建未公证的 macOS 应用。应用只查看内容，不代替完整 CLI 安装。

```bash
python3 -m venv .venv-pack
.venv-pack/bin/python -m pip install -r tools/card-viewer/packaging/requirements.txt
PYTHON=.venv-pack/bin/python bash tools/card-viewer/packaging/build_macos.sh
```

产出 _local/build/card-viewer/dist/KB Card Viewer.app 和 KB-Card-Viewer-0.2.0-unsigned.app.zip；可用时另产 dmg。构建默认清理缓存/中间文件，KEEP_WORK=1 保留。源码分发包排除 dist、.cache 和虚拟环境。

PyInstaller 包含查看器及共用 kbcli 的加载/事件/覆盖/Markdown 模块，避免与 CLI 的语义分叉。构建架构取决于构建机；未提供 Universal 应用、签名公证或 Windows/Linux 安装包。

解压后可移到 Applications；未公证应用需按 macOS 提示允许打开。首次选择包含 packs 的知识基座目录，之后记住上次目录。换目录或显式项目覆盖：

```bash
"/Applications/KB Card Viewer.app/Contents/MacOS/cardview" --choose
"/Applications/KB Card Viewer.app/Contents/MacOS/cardview" --root /path/to/kb --project my-project
```

--include-restricted 允许显示受限卡片；默认排除。旧 patch 只读预览需要 --legacy-patches；打包依赖包含其 schema 校验依赖。

产物默认写 ~/Library/Caches/kb-viewer，最近目录配置写 ~/Library/Application Support/kb-viewer；不可写时使用临时目录。应用不修改知识卡片，无网络请求。卸载删除应用即可，缓存/配置可按需清理。

测试可通过 --root <目录> --out <临时目录> --no-open，版本查看 --version；弹窗、默认浏览器启动与 Gatekeeper 交互需人工验证。
