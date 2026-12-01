# 可视化能力

## 卡片浏览

```bash
python3 "$ENTRY" --root /path/to/kb view --open
# 只生成，不自动打开；适合远程/受限环境
python3 "$ENTRY" --root /path/to/kb view --out /path/to/output
```

返回 `index.html`，用本机浏览器双击打开。单文件包含数据、样式和脚本，无服务、无外链、无网络请求。无需原生应用、Node 或额外前端安装。

可查看按域/模块分组的卡片，按类型/状态/可信度筛选、全文搜索、查看 Markdown 正文、范围、引用、证据、关系和操作历史。`/` 聚焦搜索，Esc 清空，卡片深链为 `index.html#/card/<id>`。

空知识库也能生成页面；明确说明当前没有卡片，而不是导入样例充数。内容变化后重新 view，HTML 是生成时的快照。

默认只显示基础内容。`view --project <名称>` 显式选择整卡覆盖；与 CLI 使用同一解析。restricted 默认排除，用户明确要求时才用 --include-restricted，页面显示受限标记。

交付时给 index.html 的真实可点击文件链接，说明卡片数量及解析错误。自动打开失败不等于页面生成失败，仍交付文件供用户手动打开；不要因此改用常驻服务。

## 人工评审页面

```bash
python3 "$ENTRY" --root /path/to/kb review build --scope draft --no-symbols
```

生成包含正文、范围、代码引用、证据、lint 和 diff 的评审页面，卡片默认未评审。人明确选择 approve/needsChange/reject，补齐检查项/意见后导出 review.json。

原生查看器安装包不属于本 Skill 的必需依赖；可视化直接由随 Skill 分发的生成器完成。apply 流程见 maintenance.md。

## 聚合浏览

module / requirement 以独立类型筛选；需求另有 open / closed 进度筛选。详情展示直接成员、去重的包含子级与反向入口，保留成员本身的知识状态。评审页展示直接成员状态与需求完成检查项。

任务检索、独立修订、来源维护、需求收尾和实际使用反馈见 [持续使用与维护](workflows.md)。
