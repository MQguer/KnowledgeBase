# @gagerain/knowledge-base-skill

本地知识卡片工具与 Codex Skill：沉淀、检索、校验、人工评审、离线可视化、备份迁移。没有业务样本、测试数据、设计稿或常驻服务。

## 0.5.1

评审表单支持导出状态提示、自动草稿与直接写入知识库目录；`review build --purpose knowledge|requirements` 把知识卡与需求卡分开评审，`review apply --latest` 免去报路径。卡片写作新增「只写自身主题」的 lint 警告，离线工作台与评审页共用同一套标签色板。

## 能力

支持模块/需求聚合、独立知识修订、任务上下文、需求收尾、来源跟踪、相似检查及使用反馈。升级后对旧知识目录执行 `kb-skill --root ./knowledge upgrade`，然后重新 lint/index/view。

新增 PRD 生命周期能力：版本清洗、长期修正、澄清待办、现状知识对照、需求分解及交付后的知识融合，离线页面可查看结果。日常使用见[人类指南](https://github.com/MQguer/KnowledgeBase/blob/main/SKILL-USAGE.md)。

## 快速安装

需要 Node.js 18+、Python 3.9+（含 venv/pip）。

```bash
npx @gagerain/knowledge-base-skill install
```

安装到 `~/.codex/skills/knowledge-base`，并在 Skill 自己的 `.venv` 安装 PyYAML/jsonschema。首次准备 Python 依赖需要软件源；日常使用离线可用。npm 包没有第三方 Node 依赖，也没有 postinstall 脚本；只有显式 install 命令才写入 Skill 目录和安装 Python 依赖。

已经通过 ZIP 安装过同名 Skill 时：

```bash
npx @gagerain/knowledge-base-skill install --update
```

--update 保留已有虚拟环境，更新工具与说明；不要把业务知识放进 Skill 安装目录。其他同名目录不会被强行覆盖。

## 对话使用

在 Codex 中使用 `$knowledge-base`：

- “在当前项目的 .kb 初始化空知识库。”
- “把刚才确认的结论沉淀为草稿，注明来源和适用范围。”
- “查找与缓存有关的历史结论，并引用卡片。”
- “打开知识库的可视化卡片页面。”
- “为 draft 卡片生成评审页面。”
- “备份知识库，保留评审历史。”

如果当前会话尚未列出新 Skill，可给 Agent 安装目录内的 SKILL.md 路径。详细操作在 Skill 自带 references/usage.md 中。

## 命令行使用

无需全局安装也可重复使用 npx：

```bash
npx @gagerain/knowledge-base-skill --root ./knowledge init
npx @gagerain/knowledge-base-skill --root ./knowledge doctor
npx @gagerain/knowledge-base-skill --root ./knowledge view --open
```

常用时可装全局命令：

```bash
npm install -g @gagerain/knowledge-base-skill
kb-skill --root ./knowledge search "关键词" --full
kb-skill --root ./knowledge lint --no-symbols
kb-skill --root ./knowledge review build --scope draft --no-symbols
kb-skill --root ./knowledge bundle --out ./knowledge-backup.zip
```

知识目录与 npm/Skill 安装目录独立。init 不附带示例卡；默认搜索 active/stale，找草稿时加 --status all。可视化生成可双击打开的单文件 HTML，支持搜索、筛选、引用与历史查看。

评审页面默认未评审，人填写并导出 review.json 后应用；工具不会因为检查通过自动批准草稿。

## 配置

- `CODEX_HOME`：自定义 Codex 目录，Skill 放其 skills/knowledge-base 下。
- `KB_ROOT`：默认知识目录，也可从项目 .kb 自动定位。
- `KB_SKILL_PYTHON`：指定 Python 可执行文件路径。
- `install --target <目录>`：自定义 Skill 安装目录；运行时用 `--skill-dir <目录>`。
- `install --skip-setup`：只安装文件；之后可运行 `kb-skill setup` 准备依赖。

Windows 同样通过 npx/命令行使用，不要求 Bash。更换机器后重建 Python 环境，知识库通过 bundle 迁移。

如果镜像 registry 尚未同步，可显式使用官方地址：

```bash
npx --registry=https://registry.npmjs.org @gagerain/knowledge-base-skill install
```

本包当前未附加开源许可证（UNLICENSED）。

模块/需求聚合卡支持 contains / involves。更新安装后对旧知识目录运行 `kb-skill --root ./knowledge upgrade`，再 lint/index/view；旧 Schema 自动备份。需求的人工完成评审通过后 closed，相关知识不会自动激活。

持续维护命令：revise、context、closeout、health、similar、feedback、report。卡片、sources、revisions 与反馈事件均可通过 bundle 迁移。
