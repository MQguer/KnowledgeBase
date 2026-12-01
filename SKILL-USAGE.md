# knowledge-base Skill 使用说明

此 Skill 封装知识沉淀、检索、校验、人工评审、离线可视化与备份迁移。只包含必要工具、通用 Schema、模板和说明，不包含知识基座设计文档、绩效样本卡、测试数据、原生应用或运行环境。

## 在 Codex 中使用

安装后可直接描述任务，或明确点名 `$knowledge-base`：

| 想完成的事 | 可以直接发送的请求 |
| --- | --- |
| 建立知识库 | `用 $knowledge-base 在当前项目的 .kb 初始化空知识库。` |
| 沉淀经验 | `用 $knowledge-base 把刚才确认的排查结论保存为草稿，注明来源和适用范围。` |
| 查找知识 | `用 $knowledge-base 在 /path/to/kb 查找与缓存淘汰有关的结论，并引用原卡片。` |
| 浏览可视化 | `用 $knowledge-base 打开 /path/to/kb 的可视化卡片页面。` |
| 人工评审 | `用 $knowledge-base 为该知识库的 draft 卡片生成评审页面。` |
| 应用结果 | `用 $knowledge-base 应用我从评审页面导出的 /path/to/review.json。` |
| 维护检查 | `用 $knowledge-base 检查 /path/to/kb 的结构和引用，先只报告问题。` |
| 代码影响 | `用 $knowledge-base 根据仓库映射分析未提交代码对知识卡片的影响。` |
| 聚合知识 | `用 $knowledge-base 为缓存模块建立模块卡，关联子模块与已有知识。` |
| 任务上下文 | `用 $knowledge-base 为当前任务整理适用知识、引用与待核实条件。` |
| 正式卡修订 | `用 $knowledge-base 为这张正式卡创建独立修订稿，旧版继续可用。` |
| 需求收尾 | `用 $knowledge-base 检查该需求的知识变更、遗漏和未解决反馈。` |
| 迁移备份 | `用 $knowledge-base 将 /path/to/kb 备份到 /path/to/backup.zip，保留评审历史。` |

知识目录与 Skill 安装目录分开；新库为空，不导入任何测试样例。已有知识库直接指定路径即可，不需要迁移到 Skill 内。

如果当前会话没有显示新 Skill，可在请求中给出安装后的 `knowledge-base/SKILL.md` 路径，让 Agent 读取使用。本文不假定客户端会即时刷新能力列表。

## 安装到另一台机器

下载维护者构建的 `knowledge-base.skill.zip`，将其中 knowledge-base 目录解压到 Codex skills 目录。默认安装命令（macOS/Linux）：

```bash
unzip knowledge-base.skill.zip -d ~/.codex/skills
python3 ~/.codex/skills/knowledge-base/scripts/kb.py setup
```

自定义 CODEX_HOME 时将其 skills 目录作为目标。需要 Python 3.9+；依赖 PyYAML/jsonschema 安装在 Skill 自己的 .venv，不修改系统 Python。首次 setup 需要软件源，运行期间离线可用。Windows 解压到对应目录，用 `python` 执行同一入口，无需 Bash。

升级前保留既有安装或进行目录比较；知识目录不会受 Skill 升级影响。不要把 .venv 一起迁移到另一台机器。

## 不通过对话也能使用

```bash
ENTRY="$HOME/.codex/skills/knowledge-base/scripts/kb.py"

# 创建空库；也可不传 root，默认在当前目录创建 .kb
python3 "$ENTRY" --root /path/to/project/.kb init --pack general
python3 "$ENTRY" --root /path/to/project/.kb doctor

# 查找；未评审记录需要 --status all
python3 "$ENTRY" --root /path/to/project/.kb search "缓存" --full
python3 "$ENTRY" --root /path/to/project/.kb search "缓存" --status all --full

# 检查与生成索引
python3 "$ENTRY" --root /path/to/project/.kb lint --no-symbols
python3 "$ENTRY" --root /path/to/project/.kb index --no-symbols

# 可视化：本机浏览器打开静态 HTML，无需启动服务
python3 "$ENTRY" --root /path/to/project/.kb view --open

# 生成评审页，人填写后导出 review.json
python3 "$ENTRY" --root /path/to/project/.kb review build --scope draft --no-symbols
python3 "$ENTRY" --root /path/to/project/.kb review apply /path/to/review.json --dry-run
python3 "$ENTRY" --root /path/to/project/.kb review apply /path/to/review.json

# 备份知识内容与事件
python3 "$ENTRY" --root /path/to/project/.kb bundle --out /path/to/backup.zip
```

依赖准备一次即可；入口会自动选择 Skill 内的虚拟环境。也可设置 KB_ROOT，或者从知识目录/包含 .kb 的项目子目录运行入口，减少重复传 root。

## 可视化如何使用

view 生成 `generated/viewer/index.html`，可双击离线打开。提供分组、搜索、类型/状态/可信度筛选、正文、范围、引用与历史。`/` 聚焦搜索，Esc 清空。内容改动后重新生成。

评审页与查看器是两个用途：查看器只读浏览；评审页用于人填写结论并导出 JSON。页面默认未评审，不会自动批准草稿。不能自动打开浏览器时，仍可使用输出的 HTML 路径手动打开。

## 包内结构

```text
knowledge-base/
  SKILL.md
  agents/openai.yaml
  scripts/kb.py
  scripts/runtime/       # 原 CLI 与静态查看器的必要运行文件
  references/            # 安装、沉淀、维护、可视化按需说明
  assets/templates/      # 通用模板，不是实际知识样本
```

源码位于本项目 `skills/knowledge-base`；运行代码维护源仍为 tools/kb 与 tools/card-viewer。`python3 tools/package_skill.py` 使用白名单在 `_local/build/skills` 生成独立安装目录与 ZIP，避免手工维护第二套代码。

本次面向 Codex 安装与验证；Python 入口可供其他 Agent 调用，但未自动修改或验证 Claude Code/JoyCode 的客户端适配。

模块与需求聚合详见 [聚合说明](skills/knowledge-base/references/aggregation.md)；独立修订、来源检查、相似候选和实际使用反馈详见 [持续维护](skills/knowledge-base/references/workflows.md)。旧知识目录更新 Skill 后运行 `upgrade`，再 lint/index/view；旧 Schema 自动备份。
