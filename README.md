# knowledge-base Skill

把确认过的经验、规则和实现知识保存为有来源的 Markdown 卡片，通过对话持续使用。支持需求分析与人工评审，离线工作台无需数据库或常驻服务。

工具与知识分别保存。本仓库提供通用工具、Skill、模板和合成测试，不包含维护者的业务知识、设计稿、工作记录或运行环境。

## 安装并开始使用

需要 Node.js 18+、Python 3.9+（含 venv/pip）和 Codex。

```bash
npx @gagerain/knowledge-base-skill install
```

然后在 Codex 中说：

```text
使用 $knowledge-base。
知识目录：[填写你的知识目录]
请检查这个知识库，并整理与[当前任务]有关的已有知识和待核实问题。
```

没有知识库时，可以请 Agent 在指定目录建立空库。更新已有安装使用 `install --update`，再请 Agent 升级知识目录并刷新工作台；原卡片和历史保留。

[安装与更新](npm/README.md) · [完整使用指南](SKILL-USAGE.md) · [一页式说明](https://mqguer.github.io/KnowledgeBase/) · [更新记录](CHANGELOG.md)

## 按任务选择能力

| 当前任务 | 知识基座提供什么 |
| --- | --- |
| 查找与沉淀知识 | 检索已有结论，记录范围与未命中；按来源和适用条件起草、评审知识卡 |
| 组织模块 | 聚合子模块及相关知识，成员卡片各自维护 |
| 分析需求 | 读取和清洗 PRD，保留长期修正与澄清，对照现有知识和实际实现，拆分可分配需求 |
| 预评审与开发 | 逐条裁决分析线索，确认目标、范围与验收标准；预评审通过后需求进入开发 |
| 变更与交付 | 按条款锚点只重分析受影响部分；交付后更新知识，融合完成并通过提测评审后关闭需求 |
| 离线查看与分享 | 浏览卡片、评审、处理待办；导出并复制应用提示词，或生成供同事阅读的分析包 |
| 持续维护与迁移 | 独立修订、来源复核、真实使用反馈，以及保留历史的完整备份 |

页面填写与导出后，需交给 Agent 应用才会更新知识。正式需求只表示预评审通过，不代表功能已实现；需求提测也不自动执行外部测试。

## 可选命令行入口

```bash
npx @gagerain/knowledge-base-skill --root ./knowledge init
npx @gagerain/knowledge-base-skill --root ./knowledge doctor
npx @gagerain/knowledge-base-skill --root ./knowledge view --open
npx @gagerain/knowledge-base-skill --root ./knowledge search "关键词" --full
```

详细安装配置见 [npm 说明](npm/README.md)。Agent 所需的参数、载荷和阶段约定由 [Skill 入口](skills/knowledge-base/SKILL.md) 按场景指向对应参考。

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

构建、安装验证与发布流程见 [npm 分发维护说明](NPM-USAGE.md)。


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
.venv/bin/python tools/kb/preanalysis_test.py
.venv/bin/python tools/kb/prd_test.py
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
