# kb CLI

在仓库根目录安装依赖后，使用 `./kb --root <知识目录> ...`。入口复用 Skill 的目录定位、初始化与既有 CLI；源码仓库本身不携带业务知识。

```bash
bash tools/install.sh
./kb --root ./knowledge init
./kb --root ./knowledge doctor
./kb --root ./knowledge lint --no-symbols
./kb --root ./knowledge index --no-symbols
./kb --root ./knowledge review build --scope draft --no-symbols
./kb --root ./knowledge review apply /path/to/review.json --dry-run
./kb --root ./knowledge view --open
```

依赖 Python 3.9+、PyYAML、jsonschema。完整用法见 [根 README](../../README.md) 与 [Skill 使用说明](../../SKILL-USAGE.md)。

lint、index、review build、view 支持 --project；旧 patch 用 --legacy-patches 只读兼容。review build/view 默认排除 restricted，显式 --include-restricted 开启。

review apply 检查生成会话、文件指纹、revision、当前 lint，成功写入递增 revision；重复执行会冲突，部分成功不回滚。激活统一从评审入口完成。

transition、rename、split、merge、usage 保留；拆分/融合后需整理和评审。lint 的 --staged/--changed 兼容参数执行全量检查。

regression.py、selftest.py 使用 fixtures.py 在临时目录生成通用数据；不读取归档或真实业务代码。

新增 `members/reopen` 用于聚合卡；`revise/context/closeout/health/similar/feedback/report` 支持持续维护。详见 [持续维护流程](../../skills/knowledge-base/references/workflows.md)。专项测试为 aggregate_test.py 与 sustainability_test.py，使用临时合成知识目录。
