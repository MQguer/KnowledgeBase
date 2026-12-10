# @gagerain/knowledge-base-skill

把确认过的知识保存为本地卡片，通过对话检索、整理和维护。支持需求文档分析、预评审、交付提测，以及无需服务的离线工作台；工具与业务知识分别保存。

## 安装

需要 Node.js 18+、Python 3.9+（含 venv/pip）和 Codex。

```bash
npx @gagerain/knowledge-base-skill install
```

安装到 `~/.codex/skills/knowledge-base`，并准备 Skill 自己的 Python 环境。首次安装需要联网准备依赖；后续本地工具离线可用。npm 包没有第三方 Node 依赖或自动安装脚本，只有显式运行安装命令才写入 Skill 目录。

如果当前会话尚未发现新 Skill，可重新打开会话，或请 Agent 读取安装目录中的 SKILL.md。

## 更新已有安装

```bash
npx @gagerain/knowledge-base-skill install --update
```

适用于已有 npm 或 ZIP 安装，保留虚拟环境并更新工具与说明。不要把业务知识放进 Skill 安装目录；其他同名目录不会被强行覆盖。

随后对 Agent 说：

```text
我更新了知识基座 Skill，请升级[知识目录]并刷新工作台。
保留已有卡片、历史和未完成工作。
```

升级知识目录会先备份旧格式，不强制已有需求补做预评审。更新内容见[更新记录](https://github.com/MQguer/KnowledgeBase/blob/main/CHANGELOG.md)。

## 开始使用

```text
使用 $knowledge-base。
知识目录：[填写你的知识目录]
请检查这个知识库是否可以正常使用，并整理与[当前任务]有关的知识。
```

没有知识库时，把后两句换成“请在[指定目录]建立一个空知识库，用于沉淀[项目]的知识”。新库不附带业务样本。

| 当前任务 | 可以直接对 Agent 说 |
| --- | --- |
| 查找与沉淀 | 查找已有结论并说明适用条件；把本次确认的经验整理为草稿。 |
| 分析需求 | 清洗这份 PRD，对照知识与实现，整理检索范围和分析线索，拆分需求并准备预评审。 |
| 进入开发与交付 | 预评审通过后进入开发；开发后更新有关知识，再准备需求提测。 |
| 核对代码变更 | 根据本分支或变更文件，列出受影响的卡片和待核对结论。 |
| 跟进需求变更 | 只重分析受影响条款，保留有效结论和历史裁决。 |
| 分享需求分析 | 导出包含本次版本、证据、检索范围与裁决的分析包，供同事离线阅读。 |
| 评审和待办 | 打开维护概览，按人名或需求继续处理；填写结论或答复，导出并复制提示词，再交给 Agent 应用。 |
| 维护与迁移 | 核对来源、修订知识、记录使用反馈，或完整备份并恢复知识库。 |

需求预评审通过表示需求成立，提测评审通过后关闭需求卡；不自动执行外部测试。页面填写、保存和导出后，还需要 Agent 应用结果，知识目录才会更新。

详细流程见[人类使用指南](https://github.com/MQguer/KnowledgeBase/blob/main/SKILL-USAGE.md)。

## 可选：使用命令行

无需全局安装，可以重复使用 npx：

```bash
npx @gagerain/knowledge-base-skill --root ./knowledge init
npx @gagerain/knowledge-base-skill --root ./knowledge doctor
npx @gagerain/knowledge-base-skill --root ./knowledge view --open
```

常用时也可安装全局命令：

```bash
npm install -g @gagerain/knowledge-base-skill
kb-skill --root ./knowledge search "关键词" --full
kb-skill --root ./knowledge bundle --out ./knowledge-backup.zip
```

全局安装命令不会代替首次显式安装 Skill。知识目录独立保存；默认搜索正式或待复核知识，找草稿时使用 `--status all`。离线工作台生成可双击打开的 HTML，无需启动服务。

## 自定义安装与排查

| 需要调整什么 | 方式 |
| --- | --- |
| Codex 的安装位置 | 设置 `CODEX_HOME`，Skill 位于其 skills/knowledge-base 下 |
| 默认知识目录 | 设置 `KB_ROOT`，或每次指定 `--root` |
| Python 可执行文件 | 设置 `KB_SKILL_PYTHON` |
| Skill 的独立安装目录 | `install --target <目录>`，运行时使用 `--skill-dir <目录>` |
| 先复制文件、稍后准备依赖 | `install --skip-setup`，之后运行 `kb-skill setup` |

Windows 同样通过 npx 或命令行使用，不要求 Bash。更换机器后重建 Python 环境，业务知识通过完整备份迁移。

镜像未同步新包时，可单次指定官方地址，无需更改全局配置：

```bash
npx --registry=https://registry.npmjs.org @gagerain/knowledge-base-skill install
```

本包以 [MIT 许可证](https://github.com/MQguer/KnowledgeBase/blob/main/LICENSE) 开源，安装包内附有许可证全文；不包含维护者的业务卡片、设计稿或测试数据。
