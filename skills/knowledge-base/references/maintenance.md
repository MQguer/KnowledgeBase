# 维护与人工评审

## 选择必要检查

- 只检查新卡：lint --no-symbols，结构/关系/证据/状态等本地检查。
- 需要解析真实代码：lint，或传 --repo-root /path/to/repos、多个 --repo name=path。
- 更新缓存：index --no-symbols；检查缓存与卡片是否一致用 lint --index。
- 代码影响分析用 audit --changed（工作区）、audit --range main...HEAD（分支差异）或 audit --file src/Example.java（文件可重复）。用 --repo alias=/path/to/repo 限定目标仓库，--json 返回命中卡片、文件、引用与卡片摘要。核对后可通过 revise 起草修订。

仓库路径用知识目录内 repos.local.yaml：

```yaml
repos:
  my-service: ../my-service
  my-web: ../my-web
```

相对路径从知识目录计算。映射不足或仓库无法读取时，明确说明覆盖范围，不把零命中当作完全无影响。没有映射时只能与已有卡片快照比较。普通检索不要求先扫描仓库。

## 评审闭环

1. review build --scope draft/stale/active/all/queue/changed/card:<id>；用 `--purpose knowledge` 只评审知识卡、`--purpose requirements-pre` 预评审新需求、`--purpose requirements` 评审需求提测。前者通过后进入开发，后者在交付和知识融合完成后关闭；详见 [需求预分析](preanalysis.md)。
2. 返回生成的 index.html、卡片数量和 lint 概况。需要检查符号时配置仓库；--no-symbols 不能据此宣称代码引用已验证。
3. 人查看页面、明确选择结论并导出。页面顶部常驻「已填写 N 项 · 未导出」提示，有未导出内容时关闭或刷新会触发浏览器确认；填写内容同时自动存为本机草稿，重开同一页面自动恢复，重新生成评审页后也能按卡片集合找回（卡片或来源变化时不恢复）。不通过时，「后续处置」下拉与检查项、意见在同一屏内完成填写。
4. 导出默认用「导出到知识库」：首次选目录（建议 `<知识库>/generated/review/exports`），句柄记在浏览器本地，之后同一页面路径不再询问；文件名为 `review-<会话ID>.json`，同一次评审重复导出按同名覆盖。不支持 File System Access 的浏览器（Safari/Firefox）自动降级为「下载一份」，不会静默失败。导出成功会把「请应用评审结果：<路径>」复制到剪贴板。
5. 用户提供人工结果并要求应用时，`review apply <json> --dry-run`；也可以 `review apply --latest --dry-run` 让工具按 `generated/review/exports`、各会话 `exports/`、`--from <目录>`、`~/Downloads` 顺序定位最新导出（只接受能对上既有会话 manifest 的真实评审结果，排除填写草稿、自动草稿、未填写模板及非对象 JSON）。无冲突后在该授权内执行 apply。仅生成页面的请求不授权激活。
6. 成功后 view，或按需要 index；返回实际成功/冲突/失败条目。

apply 对照会话、revision、内容 hash、完整文件指纹并重新执行本地校验。重复应用会冲突，不能改基线绕过。完整备份随包保存会话基线，恢复后可继续应用原结果。

approve：draft/stale → active，active 可复审；不通过时新表单明确选择保留或删除，详见下文。旧版未带处置字段的 reject 仍为 draft 归档、active/stale 只记录反馈。deprecated/archived 不能直接评审激活。

## 差异与维护操作

默认不加载项目差异；显式 --project 选择 overlays/<项目>/cards 的整卡覆盖，id/type 与基础卡一致。旧字段补丁为 --legacy-patches 下的只读兼容视图，不支持评审回写；新差异使用整卡覆盖。

rename 保留 alias；split/merge 产出草稿，正文需要人工整理。只有用户请求这些维护动作时才使用，不因一条检查建议自动拆卡、归档或融合。

到期只提醒，不自动改状态；不增加夜间任务、自动化或监控服务。事件与卡片一起备份，Git 操作不包含在一般维护授权中。

## 聚合卡评审

module 沿用普通人工评审。requirement 预评审增加 intent / findings 人工检查，通过后 active/development/open；提测增加 acceptance / membership 检查，通过后 active + closed；子需求需已关闭，成员资料不会自动激活。评审期间直接关联资料变更会冲突。关闭日期在复审时保留；重开用 reopen。详见 [聚合卡片](aggregation.md)。

任务检索、独立修订、来源维护、需求收尾和实际使用反馈见 [持续使用与维护](workflows.md)。

## 不通过：保留、删除与按意见重建

新表单对 needsChange/reject 要求明确 disposition=retain/delete，并填写 comment；通过不带 disposition。保留的错误正式卡进入 stale；草稿保留 draft。删除为可追溯归档，不物理移除卡片/事件；删除修订稿只撤下候选，正式版不受影响。删除正式卡时同步归档该卡尚未完成的候选，避免留下无效修订。旧导出文件未带 disposition 时沿用旧规则，不擅自将历史拒绝解释为保留。

旧知识目录首次使用前运行 `upgrade` 更新 Schema，旧 Schema 自动备份。

```bash
python3 "$ENTRY" --root "$KB" review rework
python3 "$ENTRY" --root "$KB" review rework --file /path/to/rebuild.json --by alice --dry-run
python3 "$ENTRY" --root "$KB" review rework --file /path/to/rebuild.json --by alice
```

清单返回 pending（待按意见处理）与 staged（已重建待审核），包含旧正文、元数据、历次意见、revision/内容/文件基线及已有处理说明。用户要求批量复核/重建时：

1. 优先处理 pending 项；结合用户意见读取完整卡片及实际代码/文档，判断原结论哪里错误、缺什么依据。不做简单同义改写或在旧文末追加“已修正”。无法确认的业务决定先问用户或建待办，其他项继续。
2. 保留原 ID/类型和有效范围，输出真正修正后的完整卡片及逐条处理说明；需要拆分/合并时调用已有能力并明确给用户，不借重建偷偷改变组织结构。证据只填写真实核对结果。
3. 准备以下计划，每项从当前清单复制基线；card 为与 draft 同格式的完整 payload（含 body），response 记录怎样处理原意见。工具保留 owner、既有评审意见，整批预检基线、权限与字段，发现过期则未写入任何项。
4. dry-run 后暂存草稿/修订稿，按需要 lint/index。普通草稿保留旧版快照；正式卡走独立修订；已有候选继续修订，不覆盖正式版。已完成的 PRD 需求沿既有重开/后续需求与交付收尾流程处理，不以批量重建绕过完成条件。
5. 生成新的人工评审：普通草稿用 draft，独立修订用 revisions。旧结论、意见、原稿与每轮处理说明均留存，新页面展示历次意见及本轮处理说明。**重建不等于通过，绝不替人批准。**

```json
{"items":[{"cardId":"general/design/cache/lru","baseRevision":3,"baseContentHash":"从清单复制","sourceHash":"从清单复制","response":"逐条说明核对结果和修正方式","card":{"id":"general/design/cache/lru","type":"decision","title":"修正后的结论","summary":"实际结论","owner":"alice","refs":{"codeRefs":[]},"evidence":{"items":[{"kind":"doc","ref":"materials/verified.md","status":"valid"}]},"body":"实际修正后的完整正文，包含此类型所需章节"}}]}
```

`review-work/` 留存问题清单、处理状态与历轮重建说明，随 bundle 一起迁移。基础卡批量重建不修改项目覆盖；项目评审意见按项目隔离保存在原卡与记录中，项目卡通过原有整卡覆盖编辑及 `review build --project` 重新评审，不能把项目问题写回基础卡。
