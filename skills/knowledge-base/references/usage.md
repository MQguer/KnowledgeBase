# 安装与使用

本 Skill 只有工具和通用模板，不包含业务数据、设计稿或历史测试材料。

## 安装 Skill

将 ZIP 中的 `knowledge-base/` 解压到 Codex 的 skills 目录（通常 `~/.codex/skills/`；自定义 CODEX_HOME 时在其 skills 下）。目录应直接包含 SKILL.md、scripts、references 和 assets，避免多嵌套一层。

首次准备依赖：

```bash
python3 ~/.codex/skills/knowledge-base/scripts/kb.py setup
```

Python 3.9+；两个运行依赖为 PyYAML 和 jsonschema，只装在 Skill/.venv。带 wheels 的离线包会直接使用匹配当前平台的安装文件。也可用 `setup --wheelhouse /path/to/wheels`，普通包首次准备需要可用的软件源。Windows 使用 `python` 和实际安装路径，无需 Bash、Node 或 macOS 应用。迁移 Skill 时不复制 .venv，重跑 setup。

可显式使用 `$knowledge-base`，例如“用 $knowledge-base 在当前项目初始化知识库”。若当前会话尚未列出新安装的 Skill，可提供 SKILL.md 的路径让 Agent 读取；无需修改其他客户端的全局配置。

## 先体验，再接入

在可写工作目录运行 `python3 "$ENTRY" demo --open`，默认在当前目录的 `knowledge-demo` 创建虚构样例。可显式指定独立空目录，重复运行会刷新页面并保留体验进度。用 `python3 "$ENTRY" --version` 确认工具版本。其他客户端及团队适配见 [集成说明](integrations.md)。

## 新建独立知识目录

```bash
# 后续示例先设置到本机实际入口；这个变量只是少写路径
ENTRY="$HOME/.codex/skills/knowledge-base/scripts/kb.py"
python3 "$ENTRY" --root /path/to/project/.kb init --pack general
python3 "$ENTRY" --root /path/to/project/.kb doctor
```

init 不生成任何示例卡；既有配置/卡片不覆盖。默认包 general，ID 前缀 general。需要其他包可 `init --pack engineering --prefix eng`。未传 root 时会查找当前或上级知识目录/.kb；普通知识库只有 init 可以在未找到时创建当前目录/.kb。KB_ROOT 也可指向独立知识目录。

知识目录包含 core/schema、core/lint、packs、events；持续维护另保存 sources、revisions、materials、cases 和需求材料。它们随知识目录迁移，不用复制工具代码。已有兼容的知识目录可以直接 --root 使用，不需再 init。

## 更新 Skill 与已有知识目录

安装新版 Skill 后，对已有知识目录执行升级和定向检查：

```bash
python3 "$ENTRY" --root /path/to/kb upgrade
python3 "$ENTRY" --root /path/to/kb lint --no-symbols
python3 "$ENTRY" --root /path/to/kb index --no-symbols
python3 "$ENTRY" --root /path/to/kb view
```

upgrade 只替换通用卡片 Schema，旧文件留在 generated/schema-upgrades；不会改卡片、事件、词表和本机仓库配置。自定义 Schema 先备份比对；init 仍不覆盖已有配置。

旧需求不自动添加新阶段或强制补审；新增字段的使用由当前 Skill 流程决定。
## 常用命令

```bash
python3 "$ENTRY" --root /path/to/kb search "缓存" --full
python3 "$ENTRY" --root /path/to/kb search "缓存" --status all --limit 20
python3 "$ENTRY" --root /path/to/kb draft /path/to/card.json
python3 "$ENTRY" --root /path/to/kb lint --no-symbols
python3 "$ENTRY" --root /path/to/kb index --no-symbols
python3 "$ENTRY" --root /path/to/kb view --open
python3 "$ENTRY" --root /path/to/kb review build --scope draft --no-symbols
```

search 和 context 使用相同的字段加权词项检索。`--intent current` 查现状，`--intent plan` 查计划，`--related` 查看同范围关系，`--sources` 单列普通资料最新版原文。`--out` 可保存原查询结果以便 [反馈与复测](learning.md)。默认 active/stale；--full 返回正文、引用和证据，--product 可过滤适用产品，--type 限制类型，--status all 包含草稿。新库或未评审草稿在默认搜索中不会出现。

## 备份迁移

```bash
python3 "$ENTRY" --root /path/to/kb bundle --out /path/to/knowledge-backup.zip
```

解压到新位置，使用该机器的 Skill 入口 `--root <新目录> doctor`，然后 index/lint/view。恢复时核对卡片、事件、未完成修订和文档附件；ZIP 等原始附件也随包保留，不能只搬 Markdown。业务模块可使用 build、dist 等名称，不会因此被排除。

备份保留 generated/review 下的会话 manifest、标准评审与待办导出目录中的 JSON；其他生成页、索引缓存、工具环境与本机配置省略。迁移后重新配置仓库映射，原导出结果可继续预检、应用。结果在下载目录时单独携带；浏览器中尚未导出的填写先导出。已应用的结论在卡片与事件中保留。不要解压覆盖另一套含同 ID 的知识库，先比较内容。

bundle 是当前知识目录的本地备份，不按 acl 脱敏；restricted 内容也会保留。对外分享请另选允许分发的卡片，而不是直接转发整个备份。

## 工具开发者

Skill 运行代码由原 CLI 和查看器在构建时复制，只有一个维护源；分发包自包含，不依赖原源码路径。知识库数据与 Skill 分离，升级 Skill 不会移动或覆盖知识库。

通用 Python 入口可用于支持本地 Skill 的其他 Agent。当前安装和验证面向 Codex；没有自动配置 Claude Code/JoyCode 或验证其客户端转换链路。


## 按任务继续阅读

| 任务 | 参考 |
| --- | --- |
| 卡片沉淀与引用 | [沉淀与引用](authoring.md) |
| 模块关系与需求阶段 | [聚合卡片](aggregation.md) |
| PRD 取得、清洗、拆分及交付融合 | [PRD 生命周期](prd.md) |
| 预分析线索、裁决、锚点及分析包 | [需求预分析](preanalysis.md) |
| 人工评审与结果应用 | [维护与评审](maintenance.md) |
| 持续修订、来源检查与反馈 | [持续使用与维护](workflows.md) |
| 离线页面 | [可视化](visualization.md) |
