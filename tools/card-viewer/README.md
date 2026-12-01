# 静态卡片查看器

推荐安装知识基座后使用 `./kb --root /path/to/knowledge view --open`。也可运行：

```bash
python3 tools/card-viewer/build.py --root /path/to/knowledge --out /tmp/kb-view
python3 tools/card-viewer/build.py --project my-project --open
```

生成单个自包含 index.html 和同源 data.json，离线打开，无服务、无外链。支持分类、筛选、全文检索、卡片深链与历史查看。历史使用共用事件读取，Git 不存在时回退文件时间并标为推断。

与 CLI 共用 tools/kb/kbcli 的卡片默认值、事件路径、可信度、Markdown 和项目覆盖解析。迁移时复制整个知识基座工具目录，不再单独复制 card-viewer。

默认只看基础包，--project 显式选择整卡覆盖；旧补丁需 --legacy-patches，冲突不应用。restricted 默认排除，--include-restricted 显式开启并显示受限标签。

查看器只读，不提供编辑/评审回写。生成物是快照，卡片变化后需要重建。`python3 tools/card-viewer/smoke.py` 构建到临时目录验证自包含和数据一致性。

macOS 应用打包见 packaging/README.md。推荐源码入口；应用不是安装整个知识工具链的必需步骤。
