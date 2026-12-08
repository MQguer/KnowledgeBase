# 需求预分析、人工裁决与分析包

本流程复用 PRD、需求卡、review 与交付融合，不建立另一套审批系统。先读 [PRD 生命周期](prd.md) 中当前需要的阶段。只做用户要求的范围；不强制角色签字、固定十项资产、全量扫描或召回率门槛。系统用于保存可追溯线索，不证明代码语义，也不替人决定需求是否成立。

需求阶段及状态转换统一见 [聚合卡片](aggregation.md#需求预评审与提测)。本页只展开分析依据、线索裁决和增量处理的契约。

## 保存检索与线索

`search` 与 `context` 输出 retrievalRecord，含查询、词项、实际范围、候选引用及指纹、截断与限制。读取不自动写记录；重要分析把它放入下面的 retrieval。卡片 terms/similarConcepts/triggerKeywords/aliases 参与候选检索，但同词不同模块仍需读正文判断。

```bash
python3 "$ENTRY" --root "$KB" prd anchors checkout
python3 "$ENTRY" --root "$KB" prd analyze checkout --file /path/to/analysis.json
python3 "$ENTRY" --root "$KB" prd analysis checkout
```

最小分析输入（替换实际文档版本、章节和锚点）：

```json
{"version":"v0001","retrieval":[{"query":"提交权限","scope":{"modules":["checkout"],"repositories":["sample-service"]},"outcome":"unknown","limitations":["未找到匹配知识；尚不能判断系统是否实现"]}],"findings":[{"id":"permission-boundary","sections":["s-actual"],"text":"确认本次是否扩展调用角色","verification":"pending","blocking":true,"evidence":[{"kind":"prd","section":"s-actual"}]}]}
```

outcome：found 只代表找到候选；unknown 为当前范围未发现/资料不足；not-implemented 需提供限定范围核查证据，不能由零命中自动推导。缺基础卡与缺系统能力分别描述。不为了“补卡率”写未来行为为当前事实。记录失败读取、未检查端和截断，按需要扩展搜索，不默认全库回退。

证据支持：`{"kind":"prd","section":"s-actual"}` 或 anchor；`{"kind":"card","cardId":"general/business/checkout/submit"}`；`{"kind":"code","repo":"sample-service","path":"src/Submit.java","start":12,"end":35}`。工具保存当时片段、文件/卡片指纹和仓库完整 commit、未提交文件指纹；仓库由 repos.local.yaml 映射，分析记录不保存本机绝对仓库路径。不导入受限卡片。确认“已证实”仍由 Agent 核对真实证据语义；保存成功不等于结论正确。

未提交文件包括已暂存、未暂存、新增与删除。读取分析、刷新工作台及导出分析包时，会重新核对检索记录的证据；“未实现”还核对当时声明的仓库范围，避免新增文件后继续沿用旧的缺失结论。变化记录标记 `stale:true`、`currentOutcome:unknown`，原 `outcome` 和证据保留为历史。只需重新核对相关检索记录；局部更新线索不会刷新旧检索的依据，不额外阻断无关需求。

线索可带 anchors（必须属于 sections）、impact、reason。相同 id 修订线索，`partial:true` 只替换本次提供的线索，其余保留，变化项仍显示 stale。完整输入会替换当前集合，旧分析始终在 analyses 历史中。

## 在需求预评审中裁决线索

预分析线索的技术状态 verified/pending/excluded 与人的 accept/reject/defer 分开。已排除需 reason；每条人工裁决需理由，阻塞线索待定或依据变化时不能批准需求，非阻塞待定可以继续开发。线索不全部变为卡片；只有需要用户回答的问题通过 `prd todo add` 建待办，复用结论通过正常 draft/revise 与知识评审沉淀。对话中已有明确裁决授权时可应用人工结果，不能替用户自选通过。

预评审页面可直接裁决每条线索并写理由，共用保存填写、自动草稿、目录导出、下载与复制提示词。导出对象每项 `findings` 示例：`{"permission-boundary":{"verdict":"reject","reason":"用户确认该角色不在本期范围"}}`。review apply --dry-run 检查基线、权限及相关来源；应用后保留裁决人、理由、会话和历史。只有需求意图、线索与证据仍匹配的旧裁决可用于当前需求；旧的驳回结论不会无条件屏蔽未来问题。

## 细粒度锚点与增量分析

每次 ingest 为段落、列表项、表格行保存 anchors.json。原文完整保留；相同章节中未变化内容沿用锚点，新增/删除不整体重新编号。修改、标题改名或歧义对应先作为变化，Agent 核对后才能显式对齐：

```json
{"sections":{"本版候选章节ID":"上版章节ID"},"anchors":{"本版候选锚点ID":"上版锚点ID"}}
```

对齐使用 `prd ingest ... --alignment /path/to/alignment.json`；可先正常导入查看本版候选，再引用上一版本的 ID 对齐。对齐是一对一关系，不猜测语义。保留原 ID 不代表内容未变化，指纹仍会让旧分析或裁决失效。

需求 split 的条目可增加 `anchors:["a-actual"]`；工具保存 anchorHashes。有关来源是否变化优先按这些锚点判定，无 anchors 的旧需求继续按章节保守检查。prd analysis 返回 affectedFindings；只重写受影响线索，未变化条目及历史裁决保留。未决待办仍按已有绑定章节阻塞，不借细锚点跳过用户澄清。

prd compare 给出 reusable 旧映射；本版 `prd map` 可用 `partial:true` 合并仍有效的映射，只补变化项。旧映射的卡片已变化或条款意图不一致则不能复用。历史需求保留自己的来源基线，不静默改变已开发需求或已关闭需求。

## 可移植分析包

```bash
python3 "$ENTRY" --root "$KB" prd package checkout
python3 "$ENTRY" --root "$KB" prd package checkout --out /path/to/checkout-analysis.zip
```

ZIP 含 manifest.json、report.md、PRD 原文/清洗稿/版本附件、相关卡片与来源摘录、修正、待办、检索及裁决。可直接发给没有安装环境的人阅读。它冻结本次实际使用的资料，不要求完整十项材料；更改输入后另出一份包。可按清单指纹比较版本，不能承诺 AI 重跑文本完全一致。代码摘录不是完整仓库，复现实现仍需要相应仓库 commit 与未提交来源。

包是只读分析资料，不是可直接批准的 review 文件；应用仍需原知识目录中的真实评审会话。涉及受限内容不导出普通分析包。整库迁移继续用 bundle，documents 中的分析、锚点及裁决也一起迁移。

## 分析边界

描述当前实现核对代码、配置及实际运行证据；描述业务应然规则核对用户确认的需求/决策。二者冲突并列给出，不一律以代码裁决业务。来源失效只暂停相关结论，可直接读当前来源核对，其他部分继续。优先一跳且有证据的关系，暂不建设完整调用图、自动列级血缘或常驻向量库。前端影响面、历史回放及团队度量可按实际需要扩展，不成为所有使用者的必填门禁；不编造节省时长或执行结果。
