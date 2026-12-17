# 复现与验收

在源码根目录运行以下命令。只想看效果可直接打开[离线工作台](../../docs/demo.html#/maintenance)。[项目报告](../../docs/report.html)给出解读，[实验汇总](../../docs/measurements.json)记录输入摘要、版本、方法、指标和区间。基础测试不下载模型、论文或向量库。

## 先跑一遍完整流程

使用 Python 3.9+、Git、Node.js 18+。示例为 macOS 或 Linux，在 Windows 可用 Python 启动器及虚拟环境的 Scripts 目录。若已有可用的项目环境，跳过安装。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
D=_local/reproduce
mkdir -p "$D"
.venv/bin/python tools/bench/journey.py --out "$D/journey.json"
.venv/bin/python tools/check.py
.venv/bin/python tools/bench/run.py --out "$D/team.json"
```

- `journey.py` 在新临时目录创建差旅示例，使用虚构的评审输入，执行真实命令。预期 17 项检查通过，3 题中正式通过 2 题，预演及迁移后各通过 3 题。预演、重复应用均检查磁盘状态。用 `--entry <解压包>/knowledge-base/scripts/kb.py` 可验收实际交付物。输出含本机耗时。
- `check.py` 覆盖回归、CLI、需求、工作台、打包安装、文档链接和备份等。源码包没有 Git 元数据时，先在独立解压目录执行 `git init` 供文件清单测试使用。若发现实际依赖缺失，先核对上述环境。
- `run.py` 使用本仓库 [team.json](team.json) 的 32 张人造卡片、43 道有答案题和 6 道无答案题。支持当前 Python 的 SQLite 需含 FTS5。预期新版 43 题首条正确，5 道无答案题返回空。第 49 题「报销出租车费用的上限」返回了发票卡，未能直接判空。此集是可见的产品验收样例，不评价对未知团队的泛化。

## 可选的客户端和界面测试

以下步骤独立于用户安装。网页只打开本地文件。选择已安装的 Chrome，或给布局脚本设置 `KB_CHROME` 指向兼容的 Chromium 可执行文件。

```bash
.venv/bin/python tools/check.py --browser
npm install --prefix "$D/browser" --no-audit --no-fund --ignore-scripts playwright-core@1.57.0
export NODE_PATH="$PWD/$D/browser/node_modules"
node tools/bench/layout.cjs docs/demo.html "$D/shots" workbench
node tools/bench/layout.cjs docs/index.html "$D/shots" guide
node tools/bench/layout.cjs docs/manual.html "$D/shots" manual
node tools/bench/layout.cjs docs/report.html "$D/shots" report
```

检查 320、390、768、1024、1280、1440 像素宽度及深浅主题下的控件重叠、溢出、页内导航和 JavaScript 异常。工作台额外覆盖版本切换、筛选栏下拉前后位置、评审场景切换、意见保留、反馈下载和核对结果导出。首页额外尝试所有安装方式、提示词复制、标题和桌面命令换行。每个模式最后应输出 `issueCount` 为 0。自动几何检查仍需配合人工阅读截图。修改手册后运行 `python3 tools/build_manual.py`。示例页面由 `.venv/bin/python tools/showcase.py` 生成，若要保留与该页面配套的可恢复示例，生成时加 `--bundle "$D/knowledge-demo.zip"`。

可选的异地写回测试要求体验网页和备份出自同一次生成。用下面的命令在独立目录重建配对样本，避免覆盖交付页。脚本仅在带体验标记的浏览器示例上填写虚构评审。最后一步解压到全新的临时目录，再预检、应用浏览器真实下载的文件并验证 3 道原题。

异地写回同时验证两个独立的只读挂载。8 个模拟客户端各发送 4 轮、每轮 5 种请求。只给第一份库应用修订，复用两个原有进程内对象再读一遍。共 320 次 WSGI 调用，分别核对目录、搜索、引用原文版本、关联和草稿不可见性。每轮前后核对库内文件内容摘要。该测试不启动网络监听，也不测试鉴权、并发写入或服务吞吐。

```bash
.venv/bin/python tools/showcase.py --out "$D/demo.html" --bundle "$D/knowledge-demo.zip"
node tools/bench/layout.cjs "$D/demo.html" "$D/shots" workbench
.venv/bin/python tools/bench/handoff.py "$D/knowledge-demo.zip" "$D/shots/demo-decision.json"
node tools/bench/print.cjs docs/report.html "$D/report.pdf"
```

用官方 [Python MCP SDK](https://github.com/modelcontextprotocol/python-sdk) 的新子进程做互通测试。以下可选依赖使用 Python 3.11+，本次公开测量环境为 3.14.6。

```bash
python3 -m venv "$D/client"
"$D/client/bin/python" -m pip install -r requirements.txt mcp==1.26.0
"$D/client/bin/python" tools/bench/mcp_client.py
```

预期初始化成功，可列出并调用 5 个工具，不能按标识读取示例草稿。给脚本追加安装后的 `scripts/kb.py` 可检查打包入口。客户端调用成功并不评价任一模型的回答质量。

## 公开数据与检索基线

以下联网下载仅供复现实验。数据保留在本机，使用时请查看相应许可。需 Python 3.11+ 和支持相应依赖的平台。`D` 沿用上文。独立环境避免影响用户的 Skill。

```bash
python3 -m venv "$D/eval"
P="$D/eval/bin/python"
"$P" -m pip install -r requirements.txt rank-bm25==0.2.2 numpy==2.4.2 duckdb==1.4.4
"$P" tools/bench/run.py --okapi --out "$D/team.json"
curl -fL https://huggingface.co/datasets/mteb/scifact/resolve/main/corpus.jsonl -o "$D/corpus.jsonl"
curl -fL https://huggingface.co/datasets/mteb/scifact/resolve/main/queries.jsonl -o "$D/queries.jsonl"
curl -fL https://huggingface.co/datasets/BeIR/scifact-qrels/resolve/main/test.tsv -o "$D/test.tsv"
"$P" tools/bench/run.py --okapi --scifact "$D" --out "$D/scifact.json"
curl -fL https://huggingface.co/datasets/C-MTEB/T2Reranking/resolve/main/data/dev-00000-of-00001-65d96bde8023d9b9.parquet -o "$D/t2.parquet"
"$P" tools/bench/rerank.py "$D/t2.parquet" --out "$D/t2.json" --jobs 3
```

- 英文采用 [BEIR](https://github.com/beir-cellar/beir) 中的 [SciFact](https://github.com/allenai/scifact)，从 [MTEB 镜像](https://huggingface.co/datasets/mteb/scifact/tree/main) 读取 5,183 篇标题及摘要，用 [test 相关性标注](https://huggingface.co/datasets/BeIR/scifact-qrels/tree/main) 的 300 道题做全库检索。正相关标注计为正确。未标注文本也可能有价值。
- 中文采用 [C-MTEB T2Reranking](https://huggingface.co/datasets/C-MTEB/T2Reranking/tree/main) 的开发集，逐组重排。每组按原文去重，剔除正负冲突文本和不再同时有正负例的组。6,129 组中保留 5,908 组、97,422 个候选。候选按 SHA-256 排序后送入各引擎，不保留原输入顺序。匹配不足十条时依哈希补齐剩余候选。用 `--limit 20` 只能做冒烟检查。该设置不等同官方榜单，也不能与全库检索横比。
- 两个脚本都会比对文件 SHA-256。数据变化时先按[实验汇总](../../docs/measurements.json)中的摘要确认版本，或保留新的数据快照并另行注明。输出仅含分数、编号、名次与配置等，不附公开数据全文。
- 对照包括冻结的 0.7 评分函数、Python 标准库实际 [SQLite FTS5](https://sqlite.org/fts5.html) 和可选的 [rank-bm25](https://github.com/dorianbrown/rank_bm25)。旧版预先计算文档词集；后两者与新版共享分词和字段输入，FTS5 用 OR 和默认等权 BM25，Okapi 将字段拼接。开放检索只保留 Okapi 正分，固定候选重排保留全部分数。旧版保留原分词、过滤和字段规则。对照未调参。另有中文哈希顺序参照。
- Hit@1 为首条有标注的题目比例。Recall@5 逐题计算前五找回的相关项占比后求均值。MRR@10 取前十首个正确名次的倒数后平均。nDCG@10 对前十正确项按 `1/log₂(排名+1)` 折扣再除以理想得分。以上只计有标注答案的题目，空结果率另计。配对区间按题或候选组有放回抽样 2,000 次，种子 812，取差值分布的 2.5% 与 97.5% 附近分位。不涵盖跨领域差异、参数选择或人工标注误差。
- 时间为单次本机、顺序执行、索引建好后的进程内查询，中位数与第 95 百分位分开报告。建索引、读文件、启动客户端、模型推理及网络时间不能计作同一耗时。

## 可选的 QMD 实际对照

使用 [QMD](https://github.com/tobi/qmd) 2.9.0 的 `searchLex`，在临时目录将同一批文档写为 Markdown，检查全部已索引，再跑主题问句及团队集完整标题。需 npm、适合该版本的 Node 环境与 Bun，本机使用 Bun 1.4.4 的 SQLite，无需下载模型。

```bash
npm install --prefix "$D/qmd" --no-audit --no-fund --ignore-scripts @tobilu/qmd@2.9.0
"$P" tools/bench/compare_qmd.py "$D/qmd" --out "$D/qmd-team.json"
"$P" tools/bench/compare_qmd.py "$D/qmd" --scifact "$D" --out "$D/qmd-scifact.json"
"$P" tools/bench/summarize.py "$D" --out "$D/measurements.json"
```

`qmdLex` 将用户整句直接输入原生关键词接口。`qmdSplitRrf` 是本次另写的适配层，采用与知识基座相同的查询分词，每个词单独取前十，按 `Σ 1/(60+名次)` 合并，结果相同时用文档标识排序。两者均不运行 QMD 的模型扩写、向量检索和神经重排。结果只说明该输入方式和配置下的表现。不要据此推断两套产品的综合高低。汇总脚本要求上文六份 JSON 均已生成。

## 用自己的工作做验收

1. 选同一项目的原问、同义改写、例外条件和无从判断的边界题。先由同事独立标注期望引用、禁止误引和可接受的结论，留出一批此前未用过的问题。
2. 固定知识目录和版本，先测正式知识，再预演一张候选卡。单独记录改善、退步、未变化和跳过项。不要只挑改善的题目。
3. 固定助手版本与提示词，分别生成回答。请另一位同事在看不到版本标签时核对事实、适用范围、原文和该不该保留疑问。实际答案和裁决可通过「维护与复测」保存。
4. 发布修订后复测原题，追踪过期判断。按周比较查到正确依据的比例、人工通过率、错误引用和完成一次修订的用时。样本小时报告逐题变化，不设脱离团队实际的硬性门槛。
