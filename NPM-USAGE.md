# npm 分发与使用

官方 npm 包名为 `@gagerain/knowledge-base-skill`。源码版本见 npm/package.json，在线版本通过 `npm view @gagerain/knowledge-base-skill version --registry=https://registry.npmjs.org` 确认。Skill/CLI 与独立 ZIP 共用维护源。

## 他人安装

```bash
npx @gagerain/knowledge-base-skill install
```

已有同名 Skill 时显式更新：

```bash
npx @gagerain/knowledge-base-skill install --update
```

需要 Node 18+、Python 3.9+；一次 install 会安装 Skill 并准备其独立 Python 环境。npm 包本身不运行 postinstall，不改全局 npm registry。完整说明见 npm/README.md。

随后在 Codex 用 `$knowledge-base` 沉淀/查找/维护知识，或：

```bash
npx @gagerain/knowledge-base-skill --root ./knowledge init
npx @gagerain/knowledge-base-skill --root ./knowledge view --open
```

常用可 `npm install -g @gagerain/knowledge-base-skill`，之后使用 kb-skill 命令。初次仍需显式 install Skill。

如果使用镜像但尚未同步新包，可在 npx 前指定 `--registry=https://registry.npmjs.org`，无需改全局配置。

## 维护者构建

```bash
python3 tools/package_npm.py
npm pack ./_local/build/npm/package --ignore-scripts --pack-destination ./_local/build/npm
npm publish ./_local/build/npm/gagerain-knowledge-base-skill-0.3.0.tgz --dry-run --registry=https://registry.npmjs.org
```

构建使用白名单：Node 命令入口、package.json、npm README、已有最小 Skill。没有设计文档、业务卡片、历史事件、原测试、虚拟环境或机器路径。

## 发布

先确认当前包名/version，完成 pack、实际 tarball 本地安装测试和 dry-run；再用官方 npm 登录，账号需有 gagerain scope 的发布权限：

```bash
npm login --registry=https://registry.npmjs.org
npm whoami --registry=https://registry.npmjs.org
npm publish ./_local/build/npm/gagerain-knowledge-base-skill-0.3.0.tgz --access public --registry=https://registry.npmjs.org
npm view @gagerain/knowledge-base-skill version --registry=https://registry.npmjs.org
```

登录和发布可能要求用户完成双重验证。不要把密码、Token 或验证码写入项目或对话。以实际发布成功和远端查询为准；dry-run 不代表上传。

版本升级先修改 npm/package.json，重新构建测试；已发布版本不重复覆盖。当前 license 为 UNLICENSED，没有擅自授予开源许可；需要开放许可时由维护者明确选择。

## 本地验证

```bash
.venv/bin/python tools/npm_test.py
```

测试实际 npm pack 产物、无生命周期脚本、全局安装命令链接、显式 Skill 安装、更新保留环境、自定义目录保护、CLI 转发和空库可视化。测试在临时目录，不发布或改动真实知识数据。
