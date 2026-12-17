# 可持续使用与维护

本页覆盖修订、任务上下文、需求收尾、来源维护、相似检查及使用反馈。沿用独立知识目录，以下 ENTRY 使用当前 Skill 的 scripts/kb.py 实际路径。初次使用新字段时先 upgrade；不修改业务项目路由或其他客户端配置。

## 任务开始：整理可用知识

```bash
python3 "$ENTRY" --root /path/to/kb context "缓存更新与重试" --module general/design/cache/cache-module --product web --environment test --format markdown
python3 "$ENTRY" --root /path/to/kb context "缓存更新" --requirement general/design/cache/cache-request --status all --max-chars 16000
```

默认只取 active/stale；用 --status all 查看尚未批准的知识，回答时明确状态。按模块分类或模块卡 ID 收敛；需求范围仅按明确关联读取，involves 某模块不自动扩大到该模块全部内容。产品、期间 --period-type、环境只按结构化 scope 筛选，正文 conditions 仍需核对。输出包含类型分组、摘要/正文、范围、引用 ID/相对路径/revision/内容指纹、风险提示和缺口线索。

默认正文总预算 24000 字符，可 --max-chars 调整；截断会提示按引用读取完整卡片。匹配采用本地中英文词项，无法保证语义召回或完整影响面。未命中时核对源码/资料，不制造历史结论。--out 保存报告；读取不记录使用次数或反馈。

Agent 在明确调用本 Skill 的任务中，先整理上下文，再按引用检查事实及适用条件。需求分析、开发前约束核对、问题排查和交付总结均可复用这一入口；未启用本 Skill 的普通问答不自动启动治理。

## 修改正式知识：独立修订

```bash
python3 "$ENTRY" --root /path/to/kb revise general/design/cache/lru-policy --reason "当前实现已变化"
python3 "$ENTRY" --root /path/to/kb lint --revisions --no-symbols
python3 "$ENTRY" --root /path/to/kb review build --scope revisions --repo sample-service=/path/to/service
```

revise 只针对 active/stale 的基础卡。返回 revisions/<编码ID>/card.md，编辑其正文与依据；当前正式卡继续作为默认检索结果。普通 draft 直接编辑；`lint --revisions` 检查候选，正式索引另外用 `lint --index` 检查；项目覆盖卡维护对应覆盖文件，不通过 revise 改基础卡。

人工在独立修订评审页选择结论并导出 review.json，再按既有 apply --dry-run / apply 流程应用。approve 替换正式卡并保留旧版与修订历史；needsChange 留在修订稿；reject 归档修订稿，正式卡不受影响。权限按原正式卡负责人/评审人检查，修改候选 owner 不构成审批授权。正式版、候选或来源在评审期间发生变化会冲突，不能手改基线绕过。

同一张卡同时保持一个待审修订稿，避免多份候选竞争。若正式版已变化，先用 `revise <id> --discard --reason "重新整理新版本依据"` 归档放弃旧修订，再重新 revise；原稿仍在 archive 中，可人工参考迁移内容。有待审修订时，先完成或放弃修订，再执行重命名、拆分、合并或需求重开。修订文件与 archive、baseline 都是应备份的内容，bundle 已保留；恢复后可继续应用已导出的人工结果。已完成需求的修订稿恢复 open，需再次完成评审，正式旧需求保持已关闭直到替换。

## 需求结束：知识收尾

```bash
python3 "$ENTRY" --root /path/to/kb closeout general/design/cache/cache-request --out /path/to/kb/generated/closeout.json
```

报告列出关联成员、未关闭子需求、待审/过期知识、待审修订、相关错误反馈/缺口、同模块遗漏候选、相对上次关闭的关联变化和建议动作。首次关闭没有历史基线，会明确说明；工具无法仅凭引用关系确定全部实现改动。

Agent 应结合真实需求与实现逐项决定：创建新卡、修订旧卡、确认仍有效、补充或移除关联、清理临时建议、记录未完成事项。相似或遗漏候选先核实，不自动添加、删除、合并或阻断。需求评审页自动展示收尾报告，最终仍由人确认验收与关联清单。

## 来源变化：跟踪与处理

```bash
python3 "$ENTRY" --root /path/to/kb health capture --card general/design/cache/lru-policy --repo sample-service=/path/to/service
python3 "$ENTRY" --root /path/to/kb health scan --repo sample-service=/path/to/service
python3 "$ENTRY" --root /path/to/kb health confirm --card general/design/cache/lru-policy --repo sample-service=/path/to/service --note "已核对当前代码，原规则仍适用"
```

capture 记录比较基线，不声称知识正确。scan 给出来源变化、删除、仓库未映射、未解析引用、到期、待修订和错误反馈及负责人。检测是文件级保守比较，不是完整语义调用图；缺少映射或无法解析不表示未变化。confirm 适用于人已经核对且知识仍适用的情况，需说明和可定位来源；知识需变更时用 revise。

支持类/方法、HTTP 路由、前端组件来源，以及知识目录内相对路径文档或“仓库别名:相对文档路径”。其他符号、外部文档或无法读取资料保留为待核对，不联网抓取。记录在 sources/，只含仓库别名/相对路径/指纹等可迁移信息，本机映射仍用 repos.local.yaml 或 --repo。

带仓库映射的人工 review build 会记录可定位来源，应用时核对变化；通过后保存来源基线。没有映射时不会冒称已校验。到期、反馈和文件变化只产生维护线索，不自动修改卡片状态；复核有效也不替代知识评审。

## 起草前：相似与冲突检查

```bash
python3 "$ENTRY" --root /path/to/kb similar --query "缓存更新失败后的重试"
python3 "$ENTRY" --root /path/to/kb similar --card general/design/cache/lru-policy
```

按中英文词项、正文与共享代码来源推荐候选，给出相似依据、适用范围是否重叠、正文重复及可能相反措辞；已有 contradicts 关系也会列出。它们都是核查线索，不是自动判定逻辑矛盾。优先修订现有同义卡；独立场景才另建卡，明确条件差异。没有必要对每次普通编辑强制跑全库去重。

## 任务完成：记录实际使用与缺口

```bash
python3 "$ENTRY" --root /path/to/kb feedback add --kind useful --card general/design/cache/lru-policy --task "缓存改造" --note "用于核对淘汰条件，实际减少一次重复排查"
python3 "$ENTRY" --root /path/to/kb feedback add --kind error --card general/design/cache/lru-policy --note "该规则未覆盖多实例条件，需核实"
python3 "$ENTRY" --root /path/to/kb feedback add --kind miss --query "多实例缓存失效" --task "缓存改造" --note "尚无可用知识"
python3 "$ENTRY" --root /path/to/kb feedback list --open
python3 "$ENTRY" --root /path/to/kb feedback resolve fb-实际ID --card general/design/cache/lru-policy --note "已修订并核对该场景"
python3 "$ENTRY" --root /path/to/kb report
```

useful 必须是实际引用并确认有用，同时记录 cite 使用事件；error 和 miss 形成待处理记录。--card 可重复，--module 可关联模块卡/需求卡。解决反馈需记录核对结果或处理去向，可关联成果卡；解决记录不批准该成果卡，也不代表已经覆盖全部场景。

Agent 只记录实际发生的使用及已确认反馈，不能编造节省时长或把检索命中当作有用。任务知识缺口先作为反馈保留，不自动扩充为大量草稿。显式记录不改变 search/context 只读约定。详细步骤见[资料与复测](learning.md)。离线页面“维护与复测”展示使用、错误、缺口、孤立卡和待审修订；按实际问题安排维护，无后台服务。

## 证据质量

新建卡片中的 test/run 引用默认 verification: source，表示只看到该来源。确实执行后才填写 verification: executed、result: passed/failed、verifiedAt 与 scope（覆盖场景）；业务确认用 verification: accepted，并记录真实来源/确认人。

明确的测试源码引用不再推导为执行通过。code 加有日期的实际通过测试可推导 high，但只覆盖所述范围；失败或未执行不能当通过。旧格式保持历史可信度兼容，同时在页面/任务上下文提示测试引用缺执行说明。人工评审、代码存在、执行验证和业务确认分别展示，不相互替代。需要修正旧证据时通过正常修订与人工评审维护。
