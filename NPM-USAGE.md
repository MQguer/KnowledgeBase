# npm 分发与维护

官方包名为 `@gagerain/knowledge-base-skill`，Skill、Python CLI 与独立 ZIP 共用维护源。用户安装、更新和日常使用见 [npm 安装说明](npm/README.md)；对话示例与业务流程见[人类使用指南](SKILL-USAGE.md)。

本页供维护者构建、验证和发布安装包。源码版本见 [npm/package.json](npm/package.json)，公开版本以官方 registry 查询为准：

```bash
npm view @gagerain/knowledge-base-skill version --registry=https://registry.npmjs.org
```

## 1. 构建分发包

```bash
python3 tools/package_skill.py
python3 tools/package_npm.py
npm pack ./_local/build/npm/package --ignore-scripts --pack-destination ./_local/build/npm
```

构建采用白名单：Node 命令入口、包元数据、安装说明、许可和自包含 Skill。按当前源码携带需求分析、两阶段评审、离线工作台等工具与参考，不包含业务卡片、历史事件、本地设计、测试材料、虚拟环境或机器路径。

构建结果默认在 `_local/build/`；具体 tarball 文件名以 npm pack 输出为准，不从旧文档推断版本。

## 2. 验证安装产物

```bash
.venv/bin/python tools/skill_test.py
.venv/bin/python tools/npm_test.py
```

验证在临时目录进行，覆盖独立 Skill、实际 npm pack 产物、安装与更新、环境保留、命令转发、空库及工作台，不修改真实知识数据。

将下面的路径替换为本次构建产物，检查待发布文件：

```bash
npm publish ./path/to/package.tgz --dry-run --registry=https://registry.npmjs.org
```

dry-run 只检查发布内容，不代表已经上传。新增功能还应完成对应行为验证；测试清单见[仓库开发说明](README.md#验证)。

## 3. 发布与确认

发布前核对包名和版本，更新版本后重新构建、验证；已发布版本不能覆盖。使用有 gagerain scope 发布权限的账号登录官方 registry：

```bash
npm login --registry=https://registry.npmjs.org
npm whoami --registry=https://registry.npmjs.org
npm publish ./path/to/package.tgz --access public --registry=https://registry.npmjs.org
npm view @gagerain/knowledge-base-skill version --registry=https://registry.npmjs.org
```

登录和发布可能要求账号验证或双重验证。密码、Token 和验证码不写入项目或对话。以发布成功结果和远端查询共同确认完成。

## 4. 文档与许可随版本维护

用户安装入口维护在 [npm/README.md](npm/README.md)，完整使用流程维护在 [SKILL-USAGE.md](SKILL-USAGE.md)，一页式说明维护在 [docs/index.html](docs/index.html)。新能力并入对应场景，不在各文档末尾重复追加功能公告；版本变化集中记录在 [CHANGELOG.md](CHANGELOG.md)。

仓库、独立 Skill 和 npm 包均附带 MIT 许可证。发布范围只包含通用能力和说明，业务资料继续保存在用户自己的知识目录。
