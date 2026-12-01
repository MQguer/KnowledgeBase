# 维护与人工评审

## 选择必要检查

- 只检查新卡：lint --no-symbols，结构/关系/证据/状态等本地检查。
- 需要解析真实代码：lint，或传 --repo-root /path/to/repos、多个 --repo name=path。
- 更新缓存：index --no-symbols；检查缓存与卡片是否一致用 lint --index。
- 分析未提交代码变化：audit --changed，逐映射仓库检查，不是完整调用链。

仓库路径用知识目录内 repos.local.yaml：

```yaml
repos:
  my-service: ../my-service
  my-web: ../my-web
```

相对路径从知识目录计算。映射不足或仓库无法读取时，明确说明覆盖范围，不把零命中当作完全无影响。没有映射时只能与已有卡片快照比较。普通检索不要求先扫描仓库。

## 评审闭环

1. review build --scope draft/stale/active/all/queue/changed/card:<id>。
2. 返回生成的 index.html、卡片数量和 lint 概况。需要检查符号时配置仓库；--no-symbols 不能据此宣称代码引用已验证。
3. 人查看页面、明确选择结论并导出 review.json。Agent 不自动生成全部通过的 JSON，不把 lint 通过当作人工通过。
4. 用户提供人工结果并要求应用时，review apply <json> --dry-run；无冲突后在该授权内执行 review apply。仅生成页面的请求不授权激活。
5. 成功后 view，或按需要 index；返回实际成功/冲突/失败条目。

apply 对照会话、revision、内容 hash、完整文件指纹并重新执行本地校验。重复应用会冲突，不能改基线绕过。保持会话目录至应用完成；迁移后未应用会话需重新生成。

approve：draft/stale → active，active 可复审；reject：draft 归档，active/stale 只记录反馈，后续人工处理。deprecated/archived 不能直接评审激活。

## 差异与维护操作

默认不加载项目差异；显式 --project 选择 overlays/<项目>/cards 的整卡覆盖，id/type 与基础卡一致。旧字段补丁为 --legacy-patches 下的只读兼容视图，不支持评审回写；新差异使用整卡覆盖。

rename 保留 alias；split/merge 产出草稿，正文需要人工整理。只有用户请求这些维护动作时才使用，不因一条检查建议自动拆卡、归档或融合。

到期只提醒，不自动改状态；不增加夜间任务、自动化或监控服务。事件与卡片一起备份，Git 操作不包含在一般维护授权中。

## 聚合卡评审

module 沿用普通人工评审。requirement 增加 acceptance / membership 人工检查，通过后 active + closed；子需求需已关闭，成员资料不会自动激活。评审期间直接关联资料变更会冲突。关闭日期在复审时保留；重开用 reopen。详见 [聚合卡片](aggregation.md)。

任务检索、独立修订、来源维护、需求收尾和实际使用反馈见 [持续使用与维护](workflows.md)。
