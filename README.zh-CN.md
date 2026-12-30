# Qdrant Memory MCP

**One Memory. Multiple Agents. No Lock-in.**

Codex 与其他非 Hermes Agent 的默认入口是公开稳定的 stdio MCP。
从[快速开始](docs/quickstart.zh-CN.md)开始。已发布的 `qdrant-memory-mcp==0.4.0`
固定依赖 Runtime 0.8.0，并提供四个显式记忆工具。Hermes 用户请优先使用官方
[Hermes 原生 Plugin Catalog](https://github.com/NousResearch/hermes-agent/blob/main/plugin-catalog/qdrant-memory.yaml)
及其[安装指南](https://github.com/cnkang/hermes-plugin-qdrant-memory/blob/main/INSTALL.md)。

0.4.0 客户端使用精确参数前缀
`["--from", "qdrant-memory-mcp==0.4.0", "qdrant-memory-mcp"]`。

面向 AI Agent 的持久化、可移植、权限感知记忆，以 MCP 适配层分发 Qdrant Memory Runtime。

共享生产部署请参阅[部署安全指南](docs/shared-deployment-security.md)。Owner 必须独占数据库应用写凭据，MCP 授权不能替代此要求。部署前须配置目的地保护和 shared doctor。支持边界请查看 [Owner 支持记录](docs/universal-owner-status.zh-CN.md)。

## One Memory, Multiple Agents — 可选启用的共享 owner

Runtime 提供显式启用的单 owner 共享服务和 stdio 桥接。见[共享接入指南](integrations/shared/README.md)。私有默认配置与 DSH/WorkBuddy 托管配置不变；Hermes Native Provider 自动共享提取需要显式启用 Owner 并批准捕获规则。

<!-- mcp-name: io.github.cnkang/qdrant-memory -->

[WorkBuddy 连接器](integrations/workbuddy/README.md)和
[DeepSeek Harness Bundle](integrations/dsh/bundle/README.md)复用此 stdio MCP、
托管启动器和权威 Skill。

[English](README.md)

## 已发布路径与验收范围

| 路径 | 已发布产物与固定依赖 | 当前状态与验收边界 |
|---|---|---|
| [Hermes Native Provider](docs/hermes-compatibility.md) | 官方 Hermes Plugin Catalog 0.8.1，提交 [`7d015a3892fa865d9c0e22700c8576e9575681c3`](https://github.com/cnkang/hermes-plugin-qdrant-memory/commit/7d015a3892fa865d9c0e22700c8576e9575681c3) | 需要 Hermes 1.0.1 或更高版本。在线 Catalog 和 Hermes 1.1.2 内置 Catalog 选择 0.8.1；Hermes 1.0.1 内置的备用 Catalog 选择 0.7.3。 |
| [稳定 stdio MCP](docs/quickstart.zh-CN.md) | PyPI `qdrant-memory-mcp==0.4.0`，Runtime 0.8.0 | 0.4.0 已公开发布，也是 [MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.cnkang%2Fqdrant-memory/versions/0.4.0) 中 active/latest 的条目；发布验收使用隔离 profile 和确定性 embedding fixture，不代表所有真实模型/Provider 组合均已验收 |
| [Codex 插件](plugins/qdrant-memory/README.zh-CN.md) | 自有 Marketplace 0.1.5，提交 [`118543bdb760d88ca0cf687c85bac032f29f68a3`](https://github.com/cnkang/qdrant-memory-mcp/tree/118543bdb760d88ca0cf687c85bac032f29f68a3/plugins/qdrant-memory)；MCP 0.4.0、Runtime 0.8.0（`144f3b716aa953c6a7c5e3bf0d5a1e47960bba56`）、Skill 0.4.10（`85f50ff8a880538031f27cab42c9976f571f9b2b`） | 精确版本 CLI 与受保护源码/ZIP Cloud 验收通过。尚未提交 OpenAI 公共插件目录（`NOT_SUBMITTED`）；Desktop GUI 与原生记忆接管仍未验证 |
| [DSH Bundle](docs/dsh-integration.zh-CN.md) | 已发布 npm 和 GitHub 预发行包 `0.2.0-rc.10`，支持 DSH `0.3.0-rc.3` 和 `0.3.0-rc.4`；launcher 0.1.0-rc.18、Runtime 0.8.1。**BLOCKED：** `@cnkang/qdrant-memory-dsh-bundle@0.2.0-rc.6` 缺少 `native/index.js`。 | 两个受支持的 DSH 版本均通过隔离安装、回滚和卸载检查；真实模型/Cloud 与 Desktop GUI 验收尚未完成 |
| [WorkBuddy connector](integrations/workbuddy/README.md) | GitHub release `workbuddy-v0.2.7`；launcher 0.1.0-rc.16、Runtime 0.8.0、Skill 0.4.10 | 精确 tag 打包与协议门禁通过；Marketplace GUI 导入、干净机器配置和完整重启仍未验证。0.2.8 是未发布的草稿 |
| [托管启动器](docs/desktop-only-compatibility-and-upgrade.md#managed-launcher-versions-and-installation) | npm `latest` 和 `next`：`0.1.0-rc.18`，Runtime 0.8.1 | 已发布的预发行包；各适配器保留自己的 Launcher 固定版本 |
| [Agent Skill](https://github.com/cnkang/skills/tree/skills-20261220.1/qdrant-memory) | Skill 0.4.11，见 [`skills-20261220.1`](https://github.com/cnkang/skills/releases/tag/skills-20261220.1) | 可选的使用指导；Codex 和 WorkBuddy 内嵌各自固定的 Skill 快照 |

分发状态核对于 2026-12-30。宿主适配包各自独立版本。已发布的预发行包可以安装，
但发布不等于真实模型、Cloud、Desktop 或市场验收完成；选择前请读各自宿主指南和证据。
`release-channels.json` 记录此文档快照。

最新发布的 Runtime 是
[0.8.1](https://github.com/cnkang/hermes-plugin-qdrant-memory/releases/tag/v0.8.1)。
MCP 0.4.0 仍安装 Runtime 0.8.0。2026-12-30 核对：开发提交
[`076c4b8`](https://github.com/cnkang/hermes-plugin-qdrant-memory/commit/076c4b876b3b7eb0b3724b0a49dfed25c0aaf15f)
包含未发布的更改，包括会改变 CPU embedding fingerprint 的 FastEmbed 0.10.0，
以及共享 HTTP 响应辅助模块。已发布的 Runtime 0.8.1 的 local extra 使用 FastEmbed 0.9.1。
2026-12-30 核对：开发提交
[`930c004`](https://github.com/cnkang/qdrant-memory-mcp/tree/930c0043ac35080bb2605c963dd30f53ec5c76a1)
包含未发布的 WorkBuddy 0.2.8 草稿和较早的 Launcher 源码（0.1.0-rc.16）；
最新公开 Launcher 是 0.1.0-rc.18。请安装精确的已发布版本；`main`、Git tag 和目录条目
不一定选择同一个产物。

这是 Qdrant Memory 的独立 PyPI 包装与 MCP Registry 分发仓库。
所有业务逻辑来自唯一的 [Python Runtime](https://github.com/cnkang/hermes-plugin-qdrant-memory)，
本仓库的 Python 分发包不复制 Runtime 或 [Agent Skill](https://github.com/cnkang/skills/tree/skills-20261220.1/qdrant-memory)。Codex 插件单独内嵌固定版本的 Skill。
`qdrant-memory-mcp` 直接引用 `qdrant_memory.standalone:main`，固定依赖
`hermes-plugin-qdrant-memory[mcp]==0.8.0`，不需要安装 Hermes。

Runtime 固定版本和升级指导见 [0.4.0 发布说明](docs/releases/0.4.0.zh-CN.md)。

MCP 0.4.0 于 2026-12-18 发布到
[GitHub](https://github.com/cnkang/qdrant-memory-mcp/releases/tag/v0.4.0)、
[PyPI](https://pypi.org/project/qdrant-memory-mcp/0.4.0/) 和官方 MCP Registry，
Registry 名称为 `io.github.cnkang/qdrant-memory`。该条目描述同一个 PyPI stdio 包。
Registry 条目不能证明其他目录中的一键安装可用。源码候选版不代表对应的 PyPI 或 npm 版本已经可用。

**版本：** 分发 0.4.0 固定依赖 Runtime 0.8.0，支持 MCP Python SDK 1.x 和 2.x
（`mcp>=1.30,<3`）；四个固定作用域工具和 stdio 启动参数保持一致。
下文安装命令使用这些精确版本。发行产物见
[分发 PyPI 页面](https://pypi.org/project/qdrant-memory-mcp/) 和
[Runtime PyPI 页面](https://pypi.org/project/hermes-plugin-qdrant-memory/)。三个仓库的版本独立管理。
发布顺序见[发布清单](docs/publishing.zh-CN.md)。
[可选的隔离 SDK 2.x 配置](docs/releases/0.4.0.zh-CN.md#可选隔离-stdio)使用独立 venv，
不改变默认入口或 Hermes 的依赖要求。
Skill 仅提供可选指导，不是运行依赖。Hermes 的自动提取和 prefetch 仍属于
原生集成；普通 MCP 仅执行明确请求的记忆操作，不自动提取每轮对话。

可选的 Skill 0.4.11 可通过
[Skills 安装器](https://github.com/cnkang/skills#install-one-or-several-skills)安装
（`npx skills@1.12.2 add cnkang/skills --skill qdrant-memory -a codex`；需要 Node.js
22.20.0 或更高版本）。该安装器读取 Skills 仓库的默认分支；需要精确修订时请使用上述
已发布快照。加载 Skill 只为 Agent 提供指导，不会安装 Runtime 或启用自动记忆。

## 宿主支持矩阵

验证级别：仅配置示例、协议级测试、官方 SDK/CLI 测试、真实宿主测试、真实桌面 GUI 测试、未验证。

| 集成类型 | 行为 |
|---|---|
| 原生 Provider | Hermes 通过原生插件执行自动提取和预取。 |
| 自动生命周期适配器 | 独立的宿主钩子在启用后捕获或召回记忆。 |
| 显式 MCP 工具 | Agent 按需调用搜索、新增、更新或删除。 |
| Skill 辅助使用 | 可选指令指导 Agent；Skill 本身不执行记忆操作。 |
| 实验性预览 | 需要主动启用、验收范围有限的源码或预发行功能。 |

| 宿主 | 原生 Provider | 显式 MCP 工具 | 自动捕获 | 自动召回 | 共享 Owner | 远程访问 | 验证 |
|---|---|---|---|---|---|---|---|
| Hermes | 是 | 是（通过 standalone） | 是 | 是 | 可选 | 是 | 原生 Provider；官方 Plugin Catalog 0.8.1，需要 Hermes 1.0.1 或更高版本 |
| OpenCode | 否 | 是 | 否 | 否 | 通过 Owner | 是 | OpenCode 2.5.1 在 [Linux CI](https://github.com/cnkang/qdrant-memory-mcp/actions/runs/51027798454) 中使用 Runtime 0.8.0 通过注册、连接和作用域检查；桌面 GUI 待验证 |
| Pi | 否 | 是 | 可选适配器 | 可选适配器 | 通过 Owner | 是 | Pi 1.10.0 在同一次 Linux CI 中使用 Runtime 0.8.0 和确定性模型通过发现测试及 Hermes 到 Pi 的交接测试；用户界面待验证 |
| DeepSeek Harness | 否（生命周期适配器） | 是（Bundle 默认模式或 Python overlay） | 可选预览 | 可选预览 | 通过 Owner | 是 | Bundle `0.2.0-rc.10` 已发布，支持 DSH `0.3.0-rc.3` 和 `0.3.0-rc.4`；真实模型/Cloud/Desktop 验收未完成 |
| WorkBuddy | 否 | 是（connector） | 否 | 否 | 通过 Owner | 是 | Connector 0.2.7 打包/协议通过；GUI Marketplace、干净机器和重启未验证 |
| Codex | 否 | 是 | 否 | 否 | 通过 Owner | 是 | 自有 Marketplace 0.1.5；真实 CLI 与受保护 Cloud 通过，尚未提交 OpenAI 公共目录；Desktop GUI 待验证 |
| Codex 生命周期适配器 | 否 | 使用独立的主插件 | 实验性预览 | 实验性预览 | 可选 Owner 路径 | 可选 Owner 路径 | 手动安装的实验性 0.2.2；Desktop GUI 待验证 |
| VS Code Copilot | 否 | 是（四个 MCP 工具） | 否 | 否 | 通过 Owner | 是 | [CI 配置/协议 PASS](https://github.com/cnkang/qdrant-memory-mcp/actions/runs/44061227907)；Copilot CLI 1.0.112 和 VS Code 1.146.0 桌面结果来自较早的 MCP 版本；GitHub Registry 一键安装 NOT VERIFIED |
| Claude Code 和其他 stdio 客户端 | 否 | 仅配置示例 | 否 | 否 | 通过 Owner | 仅配置示例 | 仅协议兼容；未验证 |

表中的共享 Owner 和远程访问表示可用接口。每次共享操作都需要有效授权。
配置示例不能证明某个宿主已经通过测试。

本分发不对任何 MCP 宿主自动提取对话。自动捕获与召回需要原生 Provider 或生命周期适配器。DSH 自动功能为可选预览，不包含在 Python overlay 中。真实模型/Cloud 与 Desktop GUI 验收仍待完成。
已测试的 CLI、源码修订和模型提供方见 [Codex 验证记录](docs/codex-plugin-verification.md)；
桌面 GUI 与原生记忆接管需要分别验证。
Hermes 是主要集成；其他宿主集成仅进行维护。

## 稳定 stdio 安装

请按[固定版本快速开始](docs/quickstart.zh-CN.md)逐步检查环境、建立独立 profile、
运行 `init` 和 `doctor`、复用本地模型、配置宿主并验证工具写入/检索/重连。
先在终端准备包与 profile，再连接客户端；连接时不自动安装、下载模型、初始化已有
collection 或迁移数据。Hermes profile 请使用
[Runtime 原生安装指南](https://github.com/cnkang/hermes-plugin-qdrant-memory/blob/main/INSTALL.md)。
默认不要在同一个 Hermes profile 中再注册一个 Qdrant MCP 服务。

下方命令使用已发布的 `qdrant-memory-mcp==0.4.0`，可从 PyPI 和 MCP Registry 获取。

Qdrant embedded、自托管 Server 和 Cloud，以及 Ollama 和 OpenAI 兼容的
embedding，均在 Runtime 的[配置参考](https://github.com/cnkang/hermes-plugin-qdrant-memory/blob/main/docs/configuration.md)中配置。
凭据保存在操作者的环境变量中（`QDRANT_API_KEY`、`EMBEDDING_API_KEY` 或已配置的名称），
不要将其值提交到仓库。对已有 collection 进行初始化需要操作者明确选择。
首次测试不要使用生产目的地。

## 客户端示例

Codex `config.toml`：

```toml
[mcp_servers.qdrant_memory]
command = "uvx"
args = ["--from", "qdrant-memory-mcp==0.4.0", "qdrant-memory-mcp", "--home", "/path/to/profile", "mcp"]
```

[Codex 插件](plugins/qdrant-memory/README.zh-CN.md)也会注册 MCP 服务。
同一套 Codex 配置请在插件和手动注册之间选择一种。

OpenCode V1 `opencode.json`：

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "qdrant_memory": {
      "type": "local",
      "command": ["uvx", "--from", "qdrant-memory-mcp==0.4.0", "qdrant-memory-mcp", "--home", "/path/to/profile", "mcp"],
      "enabled": true
    }
  }
}
```

OpenCode V2（包括 CI 使用的 2.5.1 CLI）使用 `mcp.servers`：

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "servers": {
      "qdrant_memory": {
        "type": "local",
        "command": ["uvx", "--from", "qdrant-memory-mcp==0.4.0", "qdrant-memory-mcp", "--home", "/path/to/profile", "mcp"]
      }
    }
  }
}
```

Pi 1.10.0 提供 `pi mcp add`：

```sh
pi mcp add qdrant-memory -- uvx --from qdrant-memory-mcp==0.4.0 qdrant-memory-mcp --home "/path/to/profile" mcp
pi mcp list
```

较早的 Pi 版本需要升级，或另外安装接受相同命令和参数的 MCP 扩展。
可选的 [Pi Owner 生命周期适配器](integrations/pi/README.md)需要单独安装。
VS Code Copilot 和 Copilot CLI 见[快速开始中的 VS Code Copilot 配置](docs/quickstart.zh-CN.md#vs-code-copilot)。

这些是配置示例；协议验收使用官方 Python MCP SDK。各宿主证据单独记录于
[架构与支持边界](docs/cross-harness-architecture.md)与 Runtime 的
[客户端证据与限制](https://github.com/cnkang/hermes-plugin-qdrant-memory/blob/main/docs/mcp.md)。

## 工具、安全与限制

| 工具 | 输入 | 用途 |
|---|---|---|
| `qdrant_memory_search` | `query`，可选 `category` | 作用域内检索，返回 ID、分数、来源 |
| `qdrant_memory_add` | `text` | 持久化显式记忆 |
| `qdrant_memory_update` | 精确 `id`、替换 `text` | 经过授权检查后更新 |
| `qdrant_memory_delete` | 精确 `id` | 经过授权检查后删除 |

profile 固定 user/agent scope；模型参数、客户端身份不能覆盖它，知道 ID 不等于获得权限。
迁移、导出、重置、批量删除仍是可信操作者 CLI 命令，见
[维护文档](https://github.com/cnkang/hermes-plugin-qdrant-memory/blob/main/docs/standalone.md)。

MCP 使用本地 **stdio**，不提供公网 HTTP/SSE 服务、远程认证、resources 或 prompts。
stdout 只承载协议，错误经过脱敏。不支持无协调的多进程写入；一个 MCP 进程会
持有 profile/destination 的 writer lease。不同 profile 或机器不共享分布式锁。

数据流为客户端 → Runtime → Embedding → Qdrant 与本地 SQLite Ledger。
本地模型与本地 Qdrant 可实现本地数据处理；云 Embedding 会接收记忆/查询文本，
云 Qdrant 会接收向量和 payload，客户端或模型也会接收召回文本。
操作者需要管理保留策略、权限与 profile 文件。

## 概念与证据

- 共享 vs 可移植 vs 备份：[Runtime 可移植性指南](https://github.com/cnkang/hermes-plugin-qdrant-memory/blob/main/docs/portability.md)
- 跨 Harness 架构：[docs/cross-harness-architecture.md](docs/cross-harness-architecture.md)
- Shared Owner 状态：[docs/universal-owner-status.zh-CN.md](docs/universal-owner-status.zh-CN.md)
- 验证限制：[docs/dsh-validation.md](docs/dsh-validation.md)

验证报告仅适用于其中记录的版本、工作负载与宿主环境。
短时协议或云端运行不能证明新版本已经通过 24 小时验收。

## 验证与开发

CI 对 Linux/macOS/Windows、Python 3.11/3.14 的 wheel/sdist 安装运行真实协议测试，
覆盖初始化、工具发现、四项操作、重启持久化与恢复、scope 拒绝、错误脱敏、stdout。
使用临时目录、Embedded Qdrant、确定性本地 HTTP Embedding fixture，
不访问私人 Qdrant、Hermes profile 或个人记忆。云服务兼容性参见 Runtime 的验证证据。

CI 从 PyPI 下载 Runtime wheel，并与 `runtime-source.json` 中的 SHA-256 核对。
不使用源码构建代替公开产物。发布流程另行验证 PyPI 上实际安装的包。

参见 [CI 与依赖维护](docs/ci.md)、[发布](docs/publishing.zh-CN.md)、
[架构](docs/architecture.md)以及可选的
[Skill](https://github.com/cnkang/skills/tree/skills-20261220.1/qdrant-memory)。

### 贡献

请使用一次性 profile 和合成数据。修改安装说明时同时更新英文和中文文档，
并在[变更日志](CHANGELOG.md)中记录用户可见的更改。保留历史发布和验证记录。
运行 `python scripts/check_release_pins.py`，检查文档是否与记录的发布元数据一致。

## 依赖边界

运行依赖仅为 `hermes-plugin-qdrant-memory[mcp]`。sdist 包含 Python 验收测试，
但不包含需要外部 Runtime checkout、DSH 客户端资源或未随 sdist 分发的 Node fixture
的测试；部分宿主锁文件与仅 Node 使用的 `.mjs` 测试也不包含在内。
wheel 仅含分发元数据。开发依赖声明在 `[project.optional-dependencies].dev`，
不会为最终用户安装。

## WorkBuddy 与 DeepSeek Harness

WorkBuddy 请使用[连接器说明](integrations/workbuddy/README.md)，DSH 请使用
[中文接入指南](docs/dsh-integration.zh-CN.md)。两者复用同一套 Runtime、四个 MCP
工具和权威 Skill，提供明确的记忆操作。已发布的[托管启动器](docs/desktop-only-compatibility-and-upgrade.md#managed-launcher-versions-and-installation)
可通过 Node.js 准备私有 Python 环境、Runtime 与 CPU 模型，托管路线不需要系统
Python、uvx 或 Ollama。DSH Bundle `0.2.0-rc.10` 已发布，可安装在受支持的 DSH 版本上；
只有已弃用的 `0.2.0-rc.6` 被禁用。独立的 Python/uvx overlay 需要单独配置。
Hermes 原有 profile 和默认配置保持不变。详见[架构与版本矩阵](docs/cross-harness-architecture.md)
和[验证范围](docs/dsh-validation.md)。
