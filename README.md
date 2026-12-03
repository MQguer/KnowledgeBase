# knowledge-base Skill

将知识保存为有来源和适用范围的 Markdown 卡片，支持沉淀、检索、校验、人工评审、离线可视化和备份迁移。无需数据库或常驻服务，运行时离线可用。

工具与知识数据分离。本仓库包含通用工具、Skill、模板和合成测试，不包含维护者的业务知识、设计稿、工作记录或运行环境。

## 0.6 系列更新

离线工作台补齐待办导出与章节层级：待办结果可一键写入知识库、复制应用提示词；浏览与评审页统一筛选、摘要与子块样式，正文与竖线间距更紧凑。上一系列的评审导出、`--purpose`、`--latest` 与 lint 规则保持可用。[更新记录](CHANGELOG.md) · [人类使用指南](SKILL-USAGE.md)

## 快速安装

需要 Node.js 18+、Python 3.9+（含 venv/pip）。

```bash
npx @gagerain/knowledge-base-skill install
```

安装后，在 Codex 中使用 `$knowledge-base`：

- “在当前项目的 .kb 初始化空知识库。”
- “把刚才确认的结论保存为草稿，注明来源和适用范围。”
- “查找缓存相关的已有结论，并引用原卡片。”
- “打开知识库的可视化卡片页面。”
- “为草稿生成评审页面。”
- “建立模块卡，聚合子模块和已有知识。”
- “整理需求关联，完成评审后关闭需求。”
- “针对当前任务整理适用知识，修订已有结论并记录使用反馈。”
- “清洗这份 PRD，先对照现状知识，再拆分可分配需求；交付后融合知识。”

已有同名 Skill 使用 `install --update`。安装不会创建样例知识，也不会移动现有数据。详见 [Skill 使用说明](SKILL-USAGE.md) 和 [npm 使用说明](npm/README.md)。

## 命令行

```bash
npx @gagerain/knowledge-base-skill --root ./knowledge init
npx @gagerain/knowledge-base-skill --root ./knowledge doctor
npx @gagerain/knowledge-base-skill --root ./knowledge view --open
npx @gagerain/knowledge-base-skill --root ./knowledge search "关键词" --full
```

可视化生成单个 HTML，双击即可离线搜索、筛选和查看卡片/历史。人工评审使用独立评审页面，人填写结论并导出 JSON 后再应用；检查通过不会自动激活草稿。

卡片、词表和评审事件保存在自己的知识目录。普通检索不写入数据；备份迁移时保留事件，工具安装目录可以独立升级。

模块卡与需求卡的关系、完成评审和重开操作见 [聚合卡片说明](skills/knowledge-base/references/aggregation.md)。更新 Skill 后，旧知识目录执行 `upgrade` 更新 Schema；卡片和事件保持原位。

持续修订、任务上下文、需求收尾、来源检查、去重和反馈处理见 [持续使用说明](skills/knowledge-base/references/workflows.md)。

## 从源码使用

```bash
bash tools/install.sh
./kb --root ./knowledge init
./kb --root ./knowledge doctor
./kb --root ./knowledge view --open
```

安装只创建本仓库 `.venv`，依赖 PyYAML/jsonschema，不改系统 Python。也可用 `PYTHON=/path/to/python ./kb ...` 指定已有环境。首次安装需要软件源或本地 wheel；Windows 可使用 Python 入口，见 Skill 使用说明。

`repos.example.yaml` 是通用仓库映射模板，复制到知识目录的 `repos.local.yaml` 后填写实际路径。符号和代码变更分析为启发式文件定位，不代表完整调用链或测试执行。

## 开发与分发

```bash
python3 tools/package_skill.py
python3 tools/package_npm.py
npm pack ./_local/build/npm/package --ignore-scripts --pack-destination ./_local/build/npm
```

Skill 与 npm 使用同一份工具源码，构建时通过白名单封装。默认生成物放 `_local/build/`，不会进入 Git。发布操作见 [npm 维护说明](NPM-USAGE.md)。可选原生查看器见 [macOS 打包说明](tools/card-viewer/packaging/README.md)。

| 目录                          | 用途                           |
| --------------------------- | ---------------------------- |
| `skills/knowledge-base/`    | Skill 入口、按需说明和通用模板           |
| `tools/kb/`                 | CLI、校验、评审、索引、维护及通用测试 fixture |
| `tools/card-viewer/`        | 离线可视化和可选原生打包源码               |
| `core/schema/`、`core/lint/` | 通用字段结构与规则目录                  |
| `npm/`                      | npm 命令入口、元数据与发布 README       |

## 验证

```bash
.venv/bin/python tools/kb/sustainability_test.py
.venv/bin/python tools/kb/aggregate_test.py
.venv/bin/python tools/kb/regression.py
.venv/bin/python tools/kb/selftest.py
.venv/bin/python tools/card-viewer/smoke.py
.venv/bin/python tools/skill_test.py
.venv/bin/python tools/npm_test.py
.venv/bin/python tools/repository_test.py
```

测试在临时目录生成通用合成数据，不依赖维护者的归档、业务仓库或账号。页面脚本与 npm 测试需要 Node；普通 Python 工具使用不需要。

维护者的设计稿、历史记录、本地知识及旧构建产物集中放 `_local/`，整个目录由 Git 忽略。`.venv`、`.codegraph` 等运行目录保持标准位置并单独忽略，不属于源码或分发包。

本项目以 [MIT 许可证](LICENSE) 开源；使用或再分发时请保留版权和许可声明。
