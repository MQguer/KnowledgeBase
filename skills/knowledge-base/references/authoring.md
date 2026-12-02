# 沉淀与引用

## 选择类型

| 类型 | 要表达的知识 | 代码引用要求 |
| --- | --- | --- |
| rule | 约束与可检查规则 | method 或 config |
| interface | 输入输出、契约与兼容边界 | method 或 api |
| flow | 入口、关键步骤、失败路径 | method |
| concept | 与系统实现有关的术语、口径 | table 或 method |
| pitfall | 已确认根因的现象、排查和解决办法 | method 或 log-key |
| module | 模块说明与成员知识入口 | 可引用真实文档，不强制代码引用 |
| requirement | 需求说明、验收及关联知识 | 可引用真实需求/验收资料 |
| decision | 背景、备选方案、取舍和影响 | 允许仅文档/人工来源 |
| todo | 需用户澄清的事项，处理状态独立于知识评审 | 绑定 PRD 条款；使用 prd todo 流程 |

保持真实类型。代码相关类型缺引用时应补充依据，不为了通过检查改成 decision。泛用的经验取舍、流程选择可用 decision，避免凭空制造代码绑定。

## 创建草稿

将字段和正文放入 JSON，调用入口 `draft <文件>`，也可 `draft -` 从标准输入读取。id 使用四段 prefix/domain/module/slug；prefix 对应包的 idPrefix。

```json
{
  "id": "general/design/cache/lru-policy",
  "type": "decision",
  "title": "缓存容量受限时采用 LRU 淘汰策略",
  "summary": "说明此策略的实际适用条件与取舍。",
  "owner": "维护人",
  "refs": {"codeRefs": []},
  "evidence": {"items": [{"kind": "doc", "ref": "实际来源文件或链接", "status": "valid"}]},
  "body": "## 背景\n填写实际问题。\n## 备选方案\n列出已比较的选项。\n## 取舍\n说明选择依据。\n## 后续影响\n说明边界与维护要求。\n"
}
```

示例只说明输入结构，不是可直接当事实提交的样本。将 owner、来源、正文换成实际信息。refs 用 repo/kind/ref 指向真实符号，不使用行号；证据来自实际材料，不能伪造执行结果。

draft 创建后返回路径，默认 status=draft、revision=1；不覆盖已有 id/alias，不接受 active。已有草稿可用文本编辑器修改，后续重新 lint；禁止直接编辑 active 以绕过评审。

可复制 `assets/templates/card.md` 手工填写。status/version/revision/schemaVersion/reviewIntervalDays/acl 等机械字段可省略，由工具提供默认值。scope 未填表示通用；实际只适用于部分产品/环境时必须补上范围。标签自由填写，正文分节仅提示。

调用 lint，报告真实错误；资料不足时保持待完善草稿，并说明还缺什么，不承诺它已通过检查。缺少证据时先补充材料，不能为了 draft 命令通过而编造来源；也可先在对话中保留待补充提纲。

## 检索与回答

1. 用主题、错误关键字、符号或同义词进行少量 search。
2. 默认 active/stale，需找尚未评审记录时显式 --status all。
3. 读取 --full 的正文、refs、evidence 和 scope。匹配摘要不等于结论适用。
4. 回答给出卡片 ID、实际文件链接及适用边界；stale/到期知识注明需要复核。
5. 没命中就如实说明，不能将本次推断冒充历史知识；用户要求沉淀时再创建草稿。

关键词查询按标题、ID、摘要、正文排序，不保证同义语义召回。检索不写 usage；需要计数时明确调用 usage --card <id> --kind read|cite。

模块与需求卡创建、关联、关闭及重开见 [聚合卡片](aggregation.md)。需求创建默认为 open，approve 表示完成并关闭，不用于立项审批。

任务检索、独立修订、来源维护、需求收尾和实际使用反馈见 [持续使用与维护](workflows.md)。
