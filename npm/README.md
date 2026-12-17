# @gagerain/knowledge-base-skill

把手册、经验、需求和依据保存到独立的本地知识库。支持离线查阅、卡片评审、需求分析和真实问题复测。

[一页导览](https://mqguer.github.io/KnowledgeBase/) · [使用指南](https://github.com/MQguer/KnowledgeBase/blob/main/SKILL-USAGE.md) · [版本记录](https://github.com/MQguer/KnowledgeBase/blob/main/CHANGELOG.md)

## 安装公开版

需要 Node.js 18+、Python 3.9+，包含 venv 和 pip。普通安装首次需联网获取依赖。

```bash
npx @gagerain/knowledge-base-skill@latest install
```

这会将工具安装到 `~/.codex/skills/knowledge-base` 并准备独立的 Python 环境。指定 `CODEX_HOME` 时使用其下的 `skills/knowledge-base`。npm 包没有第三方 Node 运行依赖。只有显式执行 `install` 才会复制技能文件。

## 试用与更新

在可写工作目录用新会话告诉助手「使用 $knowledge-base，建立一个独立的差旅体验库，打开工作台，带我看一次错答如何修订」。已有知识库就提供其实际目录。不要将业务内容放在工具目录内。

```bash
npx @gagerain/knowledge-base-skill@latest install --update
```

保留已有安装的私有环境。更新后请助手备份并检查知识目录是否需要升级，保留卡片、历史和未完成工作，重新生成工作台。版本以实际安装为准。以下命令检查安装在本机的工具。

```bash
python3 "$HOME/.codex/skills/knowledge-base/scripts/kb.py" --version
```

## 命令行与其他客户端

```bash
npm install -g @gagerain/knowledge-base-skill
kb-skill install
kb-skill demo --open
kb-skill --root ./knowledge-demo cases run --preview
kb-skill --root ./knowledge-demo mcp --config
```

已有 Skill 可跳过重复安装。体验库示例和复测需要 0.8.0 或更新版本。真实空库用 `kb-skill --root ./knowledge init`。用 `kb-skill --root ./knowledge view --open` 生成本机工作台。`mcp --config` 输出通用只读配置，`mcp --client codex` 输出 TOML，详见[接入说明](https://github.com/MQguer/KnowledgeBase/blob/main/skills/knowledge-base/references/integrations.md)。不同助手对技能目录与命令权限的要求各异。

## 手上已有安装包

本地 npm 安装包用实际路径代替下例中的文件名。完全离线时另外提供与操作系统、处理器和 Python 版本匹配的依赖目录。

```bash
npm install -g --offline ./gagerain-knowledge-base-skill-0.8.0.tgz
kb-skill install --wheelhouse ./wheels
```

也可将 ZIP 解压至选择的技能目录，再调用 `python3 knowledge-base/scripts/kb.py setup`。带 wheels 的离线 ZIP 会自动使用本地依赖。换电脑后重新准备 Python 环境。Windows 可用 `python` 加实际文件路径。

| 需要 | 做法 |
| --- | --- |
| 选择 Python | 设置 `KB_SKILL_PYTHON` 为可执行文件的路径 |
| 自定义技能位置 | `kb-skill install --target <完整技能目录>`，之后 `kb-skill --skill-dir <同一目录> demo` |
| 先复制，稍后准备 | 安装加 `--skip-setup`，之后运行 `kb-skill setup` |
| 固定知识库 | 设置 `KB_ROOT` 或每次指定 `--root`。体验命令默认创建单独的演示库 |
| 看不到新技能 | 重开会话或把安装目录中的 SKILL.md 交给助手 |
| 镜像未同步 | 单次运行 `npx --registry=https://registry.npmjs.org @gagerain/knowledge-base-skill@latest install` |

本包按 [MIT 许可](https://github.com/MQguer/KnowledgeBase/blob/main/LICENSE) 发布。仅附通用工具、技能说明、模板和按需生成的虚构示例。
