# Qdrant Memory for Codex

**One Memory. Multiple Agents. No Lock-in. 一份记忆，多个 Agent，自由迁移。**

使用现有 Qdrant Runtime，提供显式搜索、新增、更新、删除，以及 Codex v1/v2
语义记忆只读导入、可验证的 JSON/Markdown 导出。退出后无需插件即可读取数据。
支持公开接口的 harness 应优先通过其正式导入导出接口适配；不声称所有 harness
都存在原生写回 API。Codex 原生批量写回尚无验证过的稳定插件接口，交接状态为
HANDOFF_PENDING，不能将文件生成成功当作原生接管成功。

## 从自有 Marketplace 安装 0.1.5

自有 Marketplace **Kang's plugins**（`cnkang`）提供 **插件 0.1.5**，固定使用
已发布到 PyPI 的 **MCP 0.4.0 / Runtime 0.8.0**，内嵌 canonical Skill 0.4.10 的
Git 快照 `85f50ff8a880538031f27cab42c9976f571f9b2b`。
Marketplace 安装不可变的插件提交
[`118543bdb760d88ca0cf687c85bac032f29f68a3`](https://github.com/cnkang/qdrant-memory-mcp/tree/118543bdb760d88ca0cf687c85bac032f29f68a3/plugins/qdrant-memory)。
此插件提供显式 MCP 工具和 Skill 辅助使用，不包含生命周期钩子。需要单独安装的
[实验性 Codex 生命周期适配器](https://github.com/cnkang/qdrant-memory-mcp/tree/main/integrations/codex-lifecycle)
0.2.2 不属于此插件。最新的独立 Skill 0.4.11 和 Runtime 0.8.1 不会改变此插件的固定版本。

```sh
codex plugin marketplace add cnkang/qdrant-memory-mcp --ref main
codex plugin add qdrant-memory@cnkang --json
```

已登记 Marketplace 时，用 `codex plugin marketplace upgrade cnkang` 刷新，不必重复添加。
确认安装结果里的 `version` 是 `0.1.5` 后，再运行 **setup** 或在 `installedPath`
目录使用它自己的 `requirements.txt`。不要将 MCP 0.4.0 装进 0.1.4 的启动器环境。
升级时保留现有 Profile，按原升级指导更新依赖后再重连，不要重新初始化旧数据。

示例环境使用 Node 20+、uv 和 Python 3.11；Python 3.15 尚缺本地 CPU 模型所需的
ONNX Runtime wheel。[受保护 Cloud 验收](https://github.com/cnkang/qdrant-memory-mcp/actions/runs/50417857919)
验证了源码安装和 ZIP 安装。锁定 ZIP 内的 README 是发布前快照，实际安装以本在线
指南为准。该次验收不包含 Desktop GUI 或原生记忆接管。

维护者于 2026-12-18 同意就 0.1.5 接受[标准 HTTPX 残留风险](https://security.snyk.io/vuln/SNYK-PYTHON-HTTPX-23352778)一次。
[验收记录](https://github.com/cnkang/qdrant-memory-mcp/blob/main/docs/codex-plugin-verification.md#portable-015-httpx-release-decision)
说明依赖路径、防护和未覆盖范围；没有修复底层依赖，也不改变安全扫描。

每次更新插件后，重新执行英文指南中固定的 `uv pip install` 命令，再重新连接。
启动器会核对已安装的 MCP distribution 版本是否与 `release.json` 一致；版本过期时会停止，
并且不会在启动时联网安装或升级依赖。

首次运行 setup 技能，选择新建隔离 Profile、预览后迁入原生记忆，或连接已授权的
现有目的地。默认 CPU FastEmbed 0.9.1；模型约 252 MB，下载需批准，已缓存可离线。
128 token 以上输入明确失败，不静默截断，也不切换云服务。Ollama 和兼容 OpenAI
的 embedding API 需显式选择，密钥只从环境读取。Codex 登录不等于 API Key。

先运行 `qdrant-memory --home PROFILE codex --codex-home APPROVED_HOME inspect` 和
`qdrant-memory --home PROFILE codex --codex-home APPROVED_HOME migrate --dry-run`，
审核原文件内容、跳过项目、目标 Scope 后，再运行
`qdrant-memory --home PROFILE codex --codex-home APPROVED_HOME migrate --confirm --verify`。
重试使用相同的 `--codex-home APPROVED_HOME`，并支持 `--resume --retry-failed`。
默认排除原始聊天、支持证据、代码块和疑似凭据。敏感信息检测不能替代人工审核。
原生文件不会移动、覆盖或删除。自定义 `QDRANT_MEMORY_CODEX_EXECUTABLE` 时，Python
默认取其虚拟环境中的解释器；若位置不同，也要设置 `QDRANT_MEMORY_CODEX_PYTHON`。
可执行文件必须是该解释器环境中的 `qdrant-memory` 入口；路径不匹配时 launcher 会拒绝启动。
多 Agent 并发必须使用原有 Shared Owner，不能让
多个独立 Ledger 直接写同一 Collection。受保护目的地不会被迁移 CLI 绕过。

退出时用 `qdrant-memory --home PROFILE codex export --output ./新目录 --confirm`，
再用 `qdrant-memory --home PROFILE codex verify --output ./新目录` 校验。
交接目录创建在 POSIX 使用目录描述符，在 Windows 使用经检查的原生句柄和私有
ACL；不支持的文件系统以及 Windows 网络路径、重解析路径会被拒绝。标准 Runtime
JSON 导出/导入仍可用于其他接入方。
审核交接文件，通过当前 Codex 支持的交互要求保存获准事实，启用原生记忆并在新
会话确认实际接管。涉及云端模型处理需先批准。AGENTS.md 属于项目指令，不是
原生记忆导入。保留 Qdrant 直至确认迁移结果；禁用/卸载不删除数据和备份。

模型或 embedding 切换需要新的 Collection 或 Profile。创建新目的地、
重新 embedding、恢复重试并验证，经批准后切换；原 Collection 保留，用于回退。

Codex Marketplace `cnkang` 从这个公开 GitHub 仓库分发插件。OpenAI 公共目录是
另一条独立提交渠道；这个本地 stdio 插件尚未提交到该目录。真实验收和未完成项见
[验证记录](https://github.com/cnkang/qdrant-memory-mcp/blob/main/docs/codex-plugin-verification.md)。
