# 知识基座 · Knowledge Base Skill

把手册、决策、代码行为和排障经验整理成可引用的 Markdown 卡片。查答案时回到原文，修订前用真实问题比较新旧结果，正式内容由人评审。

**[一页导览](https://mqguer.github.io/KnowledgeBase/) · [使用指南](SKILL-USAGE.md) · [Agent 入口](skills/knowledge-base/SKILL.md) · [产品与验证报告](https://mqguer.github.io/KnowledgeBase/report.html) · [测试与实测数据](tools/bench/README.md) · [版本记录](CHANGELOG.md)**

## 先试一件事

直接打开[示例工作台](https://mqguer.github.io/KnowledgeBase/demo.html)或本地的 [docs/demo.html](docs/demo.html)，不需要安装。进入「维护与复测」看「数电票」为什么没找到。再点「资料与需求」核对手册变化，在「修订评审」看看改动会影响哪些问题。演示中 3 个问题有 2 个在当前版通过，预演通过 3 个。它们是虚构的教学样例。

### 用当前源码

需要 Python 3.9+，包含 venv、pip。常规运行只依赖 PyYAML 和 jsonschema。无需模型密钥、向量库或后台服务。

```bash
bash tools/install.sh
./kb demo --open
```

也可解压自包含 Skill，使用 `python3 knowledge-base/scripts/kb.py setup`，再运行 `python3 knowledge-base/scripts/kb.py demo --open`。匹配本机的离线包带 wheels，普通包首次准备需能获取依赖。Windows 用 Python 入口。示例位于独立的 `knowledge-demo`。首次在空目录创建，此后重建页面并保留进度。

### 安装公开发行版

```bash
npx @gagerain/knowledge-base-skill@latest install
```

[npm 安装器](https://www.npmjs.com/package/@gagerain/knowledge-base-skill)需要 Node.js 18+ 和 Python 3.9+。离线使用可从 [0.8.0 下载页](https://github.com/MQguer/KnowledgeBase/releases/tag/v0.8.0)获取带依赖的 Skill，或选择含体验库、手册和报告的完整包。更新、指定客户端目录及排错见[安装手册](npm/README.md)。

```text
使用 $knowledge-base。请在[独立目录]建立或打开知识库。
保存我提供的这份手册，对照已有内容，给出可评审的草稿和需要确认的冲突。
```

## 日常使用

| 目标 | 能得到什么 |
| --- | --- |
| 存资料 | 保留文本的版本、指纹、章节与行号。显示具体变化和仍引用旧条款的卡片 |
| 查知识 | 按标题、别称、摘要和正文检索，区分现状与计划，查看匹配片段、直接引用和反向引用 |
| 知识整理 | 规则、流程、概念、接口、问题经验、决策可由模块和需求引用。另生成可浏览的 Markdown 目录与变更记录 |
| 人工评审 | 工作台内直接对照原文、候选改动、关联问题与意见。导出后交助手应用，原正式版在此之前保留 |
| 需求协作 | 版本清洗、长期修正、澄清待办、现状对照、需求拆分、分析包、预评审、交付融合与提测关闭 |
| 改正错误 | 保存反馈与原检索记录，用问题集比较候选版本，单独核对实际答案。依据变化后原判断进入待重看 |
| 工程维护 | 映射实际仓库，检查代码变化、来源、过期与冲突。保留历史，支持独立备份与恢复 |

新建真实知识库时给出与安装目录分离的位置。下面的例子可在源码目录直接执行。

```bash
./kb --root ./my-library init
./kb --root ./my-library doctor
./kb --root ./my-library view --open

./kb --root ./knowledge-demo search "电子发票" --intent current --full --related
./kb --root ./knowledge-demo search "数电票" --sources
./kb --root ./knowledge-demo cases run --preview
./kb --root ./knowledge-demo wiki
```

工具只使用本地文件。工作台是可交互的离线快照，正式生效需要应用导出的结果。对外分享前核对原文、反馈和附件的可见范围。助手是否远程推理由宿主决定。

已有文档目录可先用 `./kb --root ./my-library material sync handbooks ./handbooks --dry-run` 预览。去掉 `--dry-run` 可保存新增或变化的 Markdown 和 TXT。原目录中的文件移除后，旧快照继续保留。查询 `--sources` 会将普通资料的最新原文线索和正式知识分开返回。

## 多种助手与团队

- 支持技能的助手可使用完整的 `knowledge-base/`。可运行命令的助手或脚本也可直接读写 CLI 的 JSON。
- `./kb --root ./knowledge-demo mcp --config` 输出只读连接配置。支持目录、查询、正文、关系、原文五种工具。Codex 可用 `mcp --client codex`。
- 团队可在已有认证系统中挂载只读 WSGI 接口。写入端保留人工评审与版本控制。在线鉴权、并发写入与实时协作由团队系统承担。见 [客户端与团队接入](skills/knowledge-base/references/integrations.md)。

## 验证和维护

```bash
.venv/bin/python tools/check.py
.venv/bin/python tools/bench/journey.py
.venv/bin/python tools/bench/run.py
```

验证套件需要 Node.js、Git。安装 Chrome 或 Chromium 时，`tools/check.py --browser` 增加实机布局与导出检查。可选的公开检索实验、第三方对照、SDK 联调与截图检查在 [测试手册](tools/bench/README.md) 中独立说明。公开评测数据无需随安装包分发。

| 位置 | 内容 |
| --- | --- |
| `skills/knowledge-base/` | 技能入口、参考手册与通用模板 |
| `tools/kb/kbcli/` · `tools/card-viewer/` | 运行逻辑与离线页面 |
| `core/schema/` · `core/lint/` | 卡片结构与检查规范 |
| `npm/` · `tools/package_*.py` | 安装器和白名单打包 |
| `tools/bench/` · `docs/` | 评测工具、示例页面和研究报告 |
| `_local/` | 本机资料、评测环境与构建结果，Git 忽略 |

仓库映射用 [repos.example.yaml](repos.example.yaml) 在知识目录创建本地文件。代码影响分析用于定位可能受影响的知识，人工确认时仍需检查实际调用与测试。打包、验证及发布见 [维护说明](NPM-USAGE.md)。本项目采用 [MIT 许可](LICENSE)。
