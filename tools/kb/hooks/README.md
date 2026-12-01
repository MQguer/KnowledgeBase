# 可选 Git hook / CI

hook 不是安装必需步骤。卡片较少时全量检查更简单可靠，不做暂存区内容解析。lint --staged/--changed 作为兼容参数明确执行全量卡片检查。

知识基座位于业务仓库子目录时，可在该仓库的 pre-commit 中调用已安装的知识基座入口：

```bash
/path/to/knowledge-base/kb lint --no-symbols
```

也可设置 KB_ROOT 和 PYTHON 后调用 `tools/kb/hooks/pre-commit`。请将上述调用加入已有 hook，而非覆盖用户已有 hook。不要直接复制脚本到 .git/hooks 后期待脚本相对路径仍正确。

CI：先安装 requirements.txt，再执行：

```bash
KB_ROOT=/path/to/knowledge PYTHON=/path/to/python bash tools/kb/ci/lint.sh
# 工具从脚本路径定位，KB_ROOT 指向独立知识目录
```

CI 校验完整卡片与全部包索引。缺少必要依赖时失败并提示安装，不静默跳过。若需代码引用解析，可传 --repo-root 或配置 repos.local.yaml；--no-symbols 只跳过符号解析，不能据此宣称引用仍有效。
