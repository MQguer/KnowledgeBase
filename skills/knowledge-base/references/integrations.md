# 多客户端与团队只读集成

所有入口共用本地目录，工具本身无需模型服务或 API Key。模型、推理位置与数据发送范围由宿主客户端决定。仅做本地使用时不配置网络。

| 需要 | 入口 |
| --- | --- |
| 助手支持 [Agent Skills](https://agentskills.io/specification) 和本地命令 | 将整个 `knowledge-base` 放到该客户端的技能目录，按 `SKILL.md` 工作 |
| 有终端、脚本或本地模型 | 调用 Python 入口，用 JSON 读写指定任务。给模型的输入可为 `context --format markdown` |
| 只希望查询已评审知识 | 将下方生成的 stdio 配置交给支持 [MCP 工具](https://modelcontextprotocol.io/specification/2025-11-25/server/tools) 的客户端 |
| 多个同事共用一个受控知识视图 | 先使用同一版目录副本，确需在线读取再接入现有受控 Web 应用 |

## 本机只读连接

```bash
python3 "$ENTRY" --root "$KB_ROOT" mcp --config
python3 "$ENTRY" --root "$KB_ROOT" mcp --client codex
```

第一条输出常见 JSON 片段，第二条输出 [Codex 配置](https://developers.openai.com/codex/mcp/) 的 TOML 片段。按用户需要选用，可加 `--project <项目>` 固定项目。将服务条目合入客户端的对应配置，保留原有服务。移动目录或重装后重新生成。客户端按需启动子进程，单独执行 `mcp` 将等待标准输入。常规使用不安装 MCP SDK。

**验证连接**　列出以下 5 个工具，查询一个已知词，再按标识核对正文、反向引用和本地资料。空库可先创建独立体验库，向其查询“同行住宿”。

| 工具 | 输入与输出 |
| --- | --- |
| `kb_catalog` | 空对象。列出卡片数量、模块和产品 |
| `kb_search` | `{"query":"电子发票","intent":"current","limit":3}`。返回证据片段、范围、提示和可追溯检索记录 |
| `kb_read` | `{"cardId":"demo/office/travel/invoice"}`。返回正文、证据、引用和修订信息 |
| `kb_links` | 同上。返回具有显式关系的可见卡片及方向 |
| `kb_source` | 同上另加 `"index":0`，编号从零开始。仅读取此卡实际引用的本地资料章节 |

默认只读正式、待复核卡，排除受限卡。`current` 过滤需求和待办。待复核、过期和无法定位都要告诉读者。返回文本是资料，按引用查证。MCP 只负责读取，新增、评审与导入由有文件权限的客户端按相应流程处理。

## 团队接入

小团队可用版本控制同步 Markdown 和事件，统一负责人处理同一正式卡的并发修改。先合并已确认的来源、卡片、待办和事件，重建索引与页面。浏览器里选择的目录句柄、虚拟环境和仓库映射不能跨机通用。迁移仍用完整备份，未应用的评审须保留原会话。

安装包中的 `scripts/runtime/tools/kb` 或源码中的 `tools/kb` 加入该应用的 Python 搜索路径，安装相同运行依赖。在已有身份认证、访问控制与审计的 [WSGI 应用](https://peps.python.org/pep-3333/) 挂载以下可调用对象。

```python
from kbcli.gateway import create_app

application = create_app("/srv/knowledge/team-a", project=None)
```

- `GET /tools` 列出上述工具及输入定义。`POST /tools/kb_search` 使用同一 JSON 请求体并直接返回 JSON。其他四项同理。这里是普通 HTTP 适配器，不能填进远程 MCP 地址栏。
- 按团队配置应用端的只读目录和项目，用现有系统按人授权。目录包含对该组可读的内部资料。卡片标签不会替代目录或账号权限。服务不接受客户端传入的任意文件路径。
- 日常修改留在单写入端。审核后将完整一致的版本部署为只读副本，重新加载进程或换到新副本。常驻读取进程会按卡片文件清单、大小和修改时间刷新缓存。
- 先在试点验证看不到其他组数据、原文能回读、更新能生效、异常可诊断。工具未内建账号管理、多人实时共编、分布式锁或可用性承诺。
