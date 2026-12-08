# 模块卡与需求卡

聚合卡仍是普通 Markdown 文件，使用四段 ID、refs、evidence 和 relations；引用原卡片，不复制正文。卡片分类字段 module 与 type: module 含义不同，保留原分类即可。

## 类型与关系

- module：说明模块职责、边界与阅读入口，contains 关联成员或子模块；允许同一成员归属多个模块。
- requirement：说明需求背景、范围、验收与完成总结。contains 仅关联子需求，involves 关联相关知识、模块或参考需求。
- 只有聚合卡可以 contains；involves 只用于需求卡。聚合自引用、重复关系、contains 环和不存在的目标会被 lint 报错。依赖关系与包含关系分别检查环。

模块以显式 contains 清单为准。工具只读列出相同 domain/module 分类下尚未关联的候选，不自动加入；候选不代表确定归属。父模块递归展示子模块成员并去重。

## 创建

使用 assets/templates/module.md、requirement.md，或按以下结构准备 JSON 后执行 draft。示例是字段说明，owner、ID、来源、正文和目标 ID 应替换成真实值；先创建被引用卡，再补聚合关系。

```json
{
  "id": "general/design/cache/cache-module",
  "type": "module",
  "title": "缓存模块",
  "owner": "维护人",
  "summary": "介绍缓存职责、边界与知识入口。",
  "refs": {"codeRefs": []},
  "evidence": {"items": [{"kind": "doc", "ref": "实际模块说明来源", "status": "valid"}]},
  "relations": [{"type": "contains", "targetId": "general/design/cache/lru-policy"}],
  "body": "## 模块说明\n填写真实职责。\n## 模块边界\n填写适用范围与边界。\n"
}
```

需求卡使用 type: requirement，默认 workStatus: open，正文说明需求范围和验收/完成情况；未完成时如实注明待完成事项。refs 可为空，但证据应指向真实需求、验收材料或代码，不制造通过记录。关联目标初期可增删，完成评审前整理最终清单。

## 阅读与梳理

```bash
python3 "$ENTRY" --root /path/to/kb members general/design/cache/cache-module --recursive --candidates
python3 "$ENTRY" --root /path/to/kb search "缓存" --type module --status all --full
python3 "$ENTRY" --root /path/to/kb search "缓存" --type requirement --work-status open --status all
```

members 适用于任意卡片，返回聚合成员与反向引用；--recursive 仅沿 contains 展开，不因 involves 某模块而自动将整个模块都认定为需求范围。restricted 默认不返回，可按已有授权显式包含。view 展示类型、需求进度、成员展开和反向入口；成员保留独立状态。

## 需求预评审与提测

新需求先用 `review build --scope all --purpose requirements-pre` 预评审，确认目标、范围、验收及线索裁决；通过后 active/development/open，进入开发。开发完成后用 `--purpose requirements` 提测评审。旧无阶段字段的需求保持原完成语义。先更新真实验收结果、完成总结及最终关联清单，再准备提测；人工确认普通检查项以及 acceptance（验收结果）、membership（最终关联与子需求完成）。应用通过结果后同次写入：

```yaml
status: active
workStatus: closed
closedAt: YYYY-MM-DD
```

提测时，contains 的子需求必须已经 closed；同一份人工结果中可以同时批准子需求和父需求，工具先处理子需求。dry-run 与实际应用使用相同顺序。成员知识卡不自动激活；参考卡处于 draft 或 stale 不直接阻止关闭，但评审人应确认其对验收的影响。

重命名保留旧 ID 别名；原有关系继续用于成员展示、来源指纹、评审顺序和完成检查，不需要人工修改所有旧链接。页面跳转显示当前 ID，历史卡片内容不因此重写。

需求评审记录直接关联卡的内容指纹；应用前关联内容变化则要求重新生成会话。关闭事件保留完成时的直接关联指纹，日后成员更新不自动重开需求，也不将旧完成结论解释为新版本验收。保存 Markdown 与事件即可迁移，无需额外数据库。

评审未通过时保持 open；已关闭需求复审不会更改最初关闭日期。聚合关系本身不是普通卡片审批授权。

## 重新打开

```bash
python3 "$ENTRY" --root /path/to/kb reopen general/design/cache/cache-request --reason "调整需求范围"
```

恢复 draft + open、清除当前 closedAt、保留历史事件；后续重新走完成评审。若仍有已关闭父需求包含它，先重开父需求，再重开子需求。仅修改普通关联知识不会触发重开。

## 旧知识目录升级

先更新 Skill，再执行 upgrade；工具备份并替换该知识目录的通用 Schema，不移动或批准卡片，不修改词表与本地配置。自定义 Schema 应先比对备份。之后重新 lint/index/view。普通卡片的内容指纹保持兼容，已有普通卡片人工会话仍按原基线校验。
