# 稳定版 stdio MCP：本地 Ollama 快速开始

适用于 WorkBuddy，也适用于能启动 stdio MCP 的 Codex、OpenCode 等客户端。
使用本地 Ollama 和 Qdrant embedded，不需要 Docker、Qdrant Server、云账号或
Embedding API Key。下文示例面向 `qdrant-memory-mcp==0.4.0`，固定依赖
Runtime 0.8.0；仍需 Python/uv 和一次 profile 配置。普通 MCP 只执行明确请求的记忆操作，
不会自动提取对话或预取记忆。连接器安装成功不代表存储已经就绪。
0.4.0 已发布至 [PyPI](https://pypi.org/project/qdrant-memory-mcp/0.4.0/) 和
[MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.cnkang%2Fqdrant-memory/versions/0.4.0)。
[可选 SDK 2.x/HTTPX2 路径](releases/0.4.0.zh-CN.md#可选隔离-stdio)另用独立 venv。

Hermes 用户请优先使用官方
[Hermes Plugin Catalog](https://github.com/NousResearch/hermes-agent/blob/main/plugin-catalog/qdrant-memory.yaml)
（0.8.1，需要 Hermes 1.0.1 或更高版本）和
[原生安装指南](https://github.com/cnkang/hermes-plugin-qdrant-memory/blob/main/INSTALL.md)。
默认不要在同一个 Hermes profile 中再注册一个 Qdrant MCP 服务。
其他 Agent 通过本快速开始安装 MCP 0.4.0。单独发布的 Runtime 0.8.1 不会改变该依赖。

## 1. 准备 Embedding 模型

已经安装 Ollama 和 `qwen3-embedding:4b`：打开 Ollama，直接进入下一步，
无需重复下载。可用 `ollama list` 查看已有模型。

没有 Ollama：从 [官方网站](https://ollama.com/download) 按操作系统安装。
macOS/Windows 打开应用；Linux 按官方安装说明启动服务。只有服务未运行时才执行
`ollama serve`，不要重复启动服务。然后在终端下载示例模型：

```sh
ollama pull qwen3-embedding:4b
```

这是一次模型下载，需要网络和磁盘空间；安装 MCP 不会替你安装 Ollama 或下载模型。
本地模型不需要 Ollama 云端登录或 API Key。

也可以使用已有的其他 **Embedding 模型**，但必须同时填写准确模型名和输出维度。
聊天模型不一定支持生成向量。下文配置仅对应 `qwen3-embedding:4b` 的 2560 维输出。
不要在已有存储上直接更换模型或维度；需要更换时创建新 profile，并采用明确的迁移流程。

## 2. 准备 MCP 启动环境

安装 [Python 3.11+](https://www.python.org/downloads/) 和
[uv](https://docs.astral.sh/uv/getting-started/installation/)，已有则跳过。
确认终端中能运行 `uvx --version`。WorkBuddy 等桌面客户端也必须能找到 `uvx`；
安装工具后重新打开客户端。首次启动会下载 Python 包，建议在终端先完成下一步，
避免客户端连接等待超时。无需安装 Hermes。

## 3. 创建独立 profile 并初始化一次

选择一个新的私人目录，例如用户主目录下的 `.qdrant-memory-workbuddy`。
先确认目录和其中的 `qdrant-memory.json` 都不存在；不要覆盖已有配置或 profile。
不要使用已有 Hermes 或其他 agent 的 profile。记下该目录的**绝对路径**。

在这个目录中新建 `qdrant-memory.json`，填写：

```json
{
  "schema_version": 1,
  "scope": {"user_id": "local-user", "agent_id": "workbuddy"},
  "qdrant": {"mode": "embedded", "collection": "qdrant_memory"},
  "embedding": {
    "mode": "plugin",
    "provider": "ollama",
    "model": "qwen3-embedding:4b",
    "base_url": "http://127.0.0.1:11434",
    "dimensions": 2560,
    "distance": "Cosine"
  }
}
```

下方命令安装公开的 `qdrant-memory-mcp==0.4.0`，固定依赖 Runtime 0.8.0。

其他 agent 使用各自的新目录和 `agent_id`。在终端运行下列命令，把
`/path/to/workbuddy-profile` **全部替换**为刚才的绝对路径；含空格时保留引号。
Windows 也填写实际的绝对路径，JSON 中反斜杠写成 `\\`，或使用 `/`。

```sh
uvx --from qdrant-memory-mcp==0.4.0 qdrant-memory-mcp --home "/path/to/workbuddy-profile" init
uvx --from qdrant-memory-mcp==0.4.0 qdrant-memory-mcp --home "/path/to/workbuddy-profile" doctor
```

初始化会调用本地模型、创建本地 collection，并检查模型维度和存储兼容性。
两条命令都成功后再连接。平时和重启后无需重复初始化。如遇到已有文件、已有 collection、
模型不匹配或兼容性错误、锁被占用，应先调查原因。
`WriterBusyError` 表示另一个 MCP 进程仍持有该 profile；先彻底停止该进程，再启动替代进程。
终端步骤也会预热固定版本的包，客户端可直接启动已缓存的命令。MCP 连接本身不会安装
Ollama、下载模型、初始化已有 collection 或迁移数据。不要覆盖配置、重建 profile、使用
`--force`、添加 reset 参数或删除数据/锁文件。若部分失败，先对同一 profile 运行 `doctor`
并检查结果，再决定下一步。

## 4. 在客户端连接 MCP

### VS Code Copilot

先完成步骤 1–3：启动 Embedding 服务，创建新 profile，再运行 `init` 和 `doctor`。
在工作区根目录创建 `.mcp.json`，使用 VS Code 原生 Copilot `mcpServers` 格式；
在聊天会话中选择 Copilot harness。`.vscode/mcp.json` 属于已弃用的 Local harness，
不是 Copilot 原生配置。

下方配置使用公开的 MCP 0.4.0，固定依赖 Runtime 0.8.0。

```json
{
  "mcpServers": {
    "qdrant-memory": {
      "type": "stdio",
      "command": "uvx",
      "args": ["--from", "qdrant-memory-mcp==0.4.0", "qdrant-memory-mcp", "--home", "/path/to/copilot-profile", "mcp"]
    }
  }
}
```

Manifest 中可选的 `--home` 必须位于位置参数 `mcp` 之前。如果 VS Code 进程找不到
`uvx`，把 `command` 改成它的绝对路径。这条路径只提供显式的记忆搜索、新增、更新和删除；
不会自动提取对话，也不需要安装 Hermes 或 Agent Skill。

如需测试 `main` 的本地构建或未来候选版，可以用 `uv build --wheel` 构建 wheel，再用 `uv venv` 创建并激活独立虚拟环境，
运行 `uv pip install /path/to/qdrant_memory_mcp-0.4.0-py3-none-any.whl` 安装。
将 `command` 指向安装后的
`qdrant-memory-mcp` 可执行文件的绝对路径，`args` 设为
`["--home", "/path/to/copilot-profile", "mcp"]`。使用一次性测试 profile，
或在旧 MCP 进程停下后复制现有测试 profile。

在 Copilot 工具列表确认存在 `qdrant_memory_search`、`qdrant_memory_add`、
`qdrant_memory_update` 和 `qdrant_memory_delete`。让 Copilot 使用
`qdrant_memory_add` 保存一条带唯一标记的合成测试记忆，并确认真实工具调用和返回值。
停止并重启 MCP 服务，打开新的 Copilot 会话，不要粘贴原文，再要求它使用
`qdrant_memory_search` 找回该标记。

Embedded profile 同一时间只允许一个 writer lease。修改 `.mcp.json` 时，Copilot
可能为多个已打开的会话启动服务。第二个使用同一 profile 的进程会在初始化时收到
`WriterBusyError`。测试重启召回前，先停止上一会话的 MCP 进程并确认它已退出，
再打开新 Copilot 会话，让它启动新的 MCP 进程。

| 验证项 | 状态 |
|---|---|
| VS Code Copilot 桌面版，0.3.6 候选包 | PASS — macOS arm64，VS Code 1.146.0，Copilot harness，工作区 `.mcp.json`，本地 wheel，PyPI Runtime 0.7.2，MCP SDK 2.3.0。旧版记录召回、新增、搜索、重启召回、更新和删除均通过。 |
| VS Code Copilot 桌面版，PyPI 0.3.5 | PASS — VS Code 1.146.0，Runtime 0.7.1。发现四个工具，重启后在新会话成功召回。 |
| VS Code Copilot 桌面版，PyPI 0.3.6 | 已发布。上一条宿主结果使用候选 wheel；未记录用公开包复测的结果。 |
| MCP 0.4.0 发布验收 | PASS — 公开 wheel/sdist 通过 SDK 1.x/2.x 检查，随后从 PyPI 全新安装并通过六项测试。[发布 workflow](https://github.com/cnkang/qdrant-memory-mcp/actions/runs/50233941031)。该发布记录不包含 MCP 0.4.0 的 VS Code 或 Copilot GUI 测试。 |
| MCP 0.3.7 发布验收 | 通过：公开 wheel/sdist 安装、SDK 1.x/2.x 检查和 stdio 协议门禁。[发布 workflow](https://github.com/cnkang/qdrant-memory-mcp/actions/runs/45138420470) |
| Copilot CLI | PASS — GitHub Copilot CLI 1.0.112 已发现四个工具，并通过 stdio 对公开发布的 `qdrant-memory-mcp==0.3.5` 实际调用新增和搜索；重启 MCP 进程后，新 CLI 进程和会话召回了同一条合成记录 |
| GitHub Registry 一键安装 | NOT VERIFIED；手动配置不等于目录安装 |

2026-11-17，PyPI 0.3.5 安装保存并召回了合成标记
`VSCOPILOT-20261117-IK3Y7SOJ`，ID 为 `20251dcf-3e15-5586-919d-838412bc392f`。
2026-11-18，从 `76177dd` 构建的 0.3.6 wheel 在复制的 0.3.5 测试 profile 中找回
同一 ID。候选包新增 `VSCOPILOT-036-20261118-N8Q4HX`，返回 ID
`0abce594-6ce3-526a-8a0b-ac8ffe0849ac`。停止 MCP 进程前，以及新 Copilot 会话
启动新进程后，搜索均返回该 ID。更新后的文本也能读回，ID 保持一致。删除后，
再次搜索该标记，结果中没有该标记或 ID。

截至 2026-12-27，MCP Registry 条目 `io.github.cnkang/qdrant-memory` 将
`0.4.0` 标记为 active/latest。Registry 发布不能证明 GitHub 目录一键安装已通过。

### GitHub Copilot CLI

使用独立 profile 完成步骤 1–3，然后注册同一个已发布的包：

```sh
copilot mcp add qdrant-memory -- uvx --from qdrant-memory-mcp==0.4.0 qdrant-memory-mcp --home "/path/to/copilot-profile" mcp
copilot mcp list
```

此命令将服务保存到 `~/.copilot/mcp-config.json`。Copilot CLI 也会读取受信任项目的
`.mcp.json`；同一 profile 只选择一种注册方式。参见
[GitHub Copilot CLI 指南](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-mcp-servers)。
Copilot CLI 通过此连接提供显式 MCP 工具。

### WorkBuddy 与其他 stdio MCP 客户端

WorkBuddy 中添加自定义 stdio MCP，使用以下配置；将路径替换为步骤 3 的同一个目录。
受管连接器使用其数据根目录下的 `profiles/workbuddy/local`，不会自动选择这里的
自定义 profile。直接运行不带 `--home` 的 uvx 接口才默认使用 `~/.qdrant-memory`。
此设置只启用一个实例，避免同时启用受管连接器与自定义实例。

下方配置面向 MCP 0.4.0，固定依赖 Runtime 0.8.0。

```json
{
  "mcpServers": {
    "qdrant-memory": {
      "type": "stdio",
      "command": "uvx",
      "args": ["--from", "qdrant-memory-mcp==0.4.0", "qdrant-memory-mcp", "--home", "/path/to/workbuddy-profile", "mcp"],
      "timeout": 30000
    }
  }
}
```

如果桌面客户端找不到 `uvx`，将 `command` 改为它的绝对路径。
Codex、OpenCode、Pi 的配置格式见 [客户端示例](../README.zh-CN.md#客户端示例)，
使用同样的命令和参数即可。Pi 1.10.0 支持 `pi mcp add`；较早的 Pi 版本需要升级或
单独安装 MCP 扩展。OpenCode V1 和 V2 的配置格式不同，客户端示例中均有说明。

## 5. 保存并验证第一条记忆

只在第 3 步新建的测试配置中验证。使用虚构事实：

1. “请用记忆工具保存一条测试事实：金盏花项目用杏色标记测试构建。”检查添加工具是否返回 ID，记下它以便清理。
2. 重启客户端并**新建对话**，不要复制前一轮的消息。问：“请用记忆工具查一下，金盏花项目用什么颜色标记测试构建？”
3. 检查搜索结果是否包含原 ID，并确认最终回答是“杏色”。回答正确却没有匹配的搜索结果，不代表使用了记忆。
4. 如需清理，只在这个测试配置中按准确 ID 删除测试记录。

列出四个工具仅证明工具可被发现。上述步骤验证的是显式 MCP 调用，不是 Hermes 自动召回。

搜索时通常省略可选的 `category` 筛选项。它精确匹配已保存的分类元数据，
主题关键词请放在 `query` 中。手动保存的记忆可能没有分类。

确认搜索工具确实返回记录，不能只看模型口头回答。需要修改或删除时先搜索，
让客户端使用搜索结果的准确 ID。不要保存密码、API Key 等秘密。

MCP 只执行显式搜索、保存、更新和删除，不会自动提取全部聊天内容。
本地路径中的记忆和查询发送到本机 Ollama，向量与记忆保存在本机 Qdrant/ledger；
召回内容也会返回客户端，并可能交给它使用的聊天模型。

## 遇到问题时

| 现象 | 下一步 |
| --- | --- |
| 找不到 `ollama` | 安装 Ollama，重开终端；已安装则检查其命令路径 |
| 连接本地模型失败 | 打开 Ollama，确认服务地址为 `http://127.0.0.1:11434`；自定义地址需同步修改新 profile |
| 模型不存在 | 用 `ollama list` 核对名称；仅在缺失时运行上面的 `ollama pull` |
| 模型不能生成向量/维度不匹配 | 核对它是 Embedding 模型；新 profile 使用正确维度，已有 collection 不自动重建 |
| 找不到 `uvx` | 安装 uv，重开桌面客户端，或在配置中指定 uvx 的绝对路径 |
| 连接超时 | 先在终端完成包下载、`init` 和 `doctor`，确认 Ollama 可用后重连 |
| profile/collection 未初始化 | 核对配置与命令中的 `--home` 路径完全一致，再对该新 profile 执行初始化 |
| 写入锁被占用 | 关闭正在使用同一 profile/存储的另一个 MCP、CLI 或 Hermes 进程后重试 |

当前错误信息经过脱敏，未必包含上述操作指引；可按本表排查。
不要公开包含个人路径、记忆内容或凭证的配置和日志。
服务细节见 [Ollama 快速入门](https://docs.ollama.com/quickstart) 与
[Embedding API](https://docs.ollama.com/api/embed)。
