# 发布清单

[English](publishing.md) | [简体中文](publishing.zh-CN.md)

## MCP 0.4.0 已发布版本

MCP 0.4.0 于 2026-12-18 发布到
[GitHub](https://github.com/cnkang/qdrant-memory-mcp/releases/tag/v0.4.0)、
[PyPI](https://pypi.org/project/qdrant-memory-mcp/0.4.0/) 和
[MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.cnkang%2Fqdrant-memory/versions/0.4.0)。
MCP 0.4.0 仅更新 Python 包和 Registry，与 npm Launcher、Bundle、WorkBuddy 和
Codex 各自的发布独立。[发布说明](releases/0.4.0.zh-CN.md)记录精确的公开 Runtime
0.8.0 和隔离安装方式。用 [Runtime 发布工作流](https://github.com/cnkang/hermes-plugin-qdrant-memory/actions/runs/50064788562)
核对 `runtime-source.json` 中的两个公开产物摘要与证明。

### MCP 0.4.0 的 HTTPX 单次发布例外

维护者于 2026-12-18 单独批准：仅对固定 Runtime 0.8.0 的 `qdrant-memory-mcp==0.4.0`
接受 [SNYK-PYTHON-HTTPX-23352778](https://security.snyk.io/vuln/SNYK-PYTHON-HTTPX-23352778)
在下列既有依赖路径上的剩余风险。本次授权独立于 Runtime 0.8.0 自身的发布决定，
不适用于后续版本或其他产品，不修改扫描、严重度阈值、必需审查或发布保护。

MCP 发行包不直接声明 HTTPX。此次只把 Runtime 的准确固定版本从 0.7.3 更新到 0.8.0；
两版 Runtime 都直接依赖标准 HTTPX，也经由 Qdrant Client 间接依赖它。原已支持的 MCP
Python SDK 1.30.0 也依赖标准 HTTPX；SDK 2.3.0 改用 HTTPX2，但不会移除 Runtime 的
依赖路径。Runtime 0.8.0
增加了 Qdrant REST 响应防护，并保留自身 HTTP 调用的防护。Qdrant REST 仍使用标准 HTTPX，
未压缩响应没有通用的大小上限；这些措施不修复依赖本身。新增发现或依赖路径变动需另行审查。

目标主干提交通过全部规定检查，并满足现有环境审批后，受保护的 `v0.4.0` 工作流先发布 PyPI，
验证公开安装，再发布 Registry 条目。两处都验证成功后才宣布可用。Python 版本 tag
不再自动准备新的 WorkBuddy 草稿；其独立发布仍使用 `workbuddy-v*`，历史 tag
上的 WorkBuddy 重试不受影响。

## 0.3.1 历史发布清单

在操作员明确确认 Runtime/PyPI/Registry 发布之前，不执行任何发布 tag 或 workflow
dispatch。

构建前在 release PR 中准备版本化的包及 Registry 元数据、README 示例和发布说明。
`verify_metadata.py` 要求 README 的安装固定版本与发行包版本一致，且 PyPI 文件不可变。
示例仅标识目标发行版本，不能证明该版本已公开可用。使用安装命令前，须核实准确的公开
版本。只有下列检查确认两个公开端点后，才可宣布发布已可用。

1. 核验已公开的 Runtime 0.6.0 发行版及准确依赖。不要为本次分发重新创建其 tag，
   也不要再次发布。
2. 复核已有的 PyPI Trusted Publisher（PyPI 账号步骤）：
   - `hermes-plugin-qdrant-memory`：owner `cnkang`，仓库
     `hermes-plugin-qdrant-memory`，workflow `publish.yml`，环境 `pypi`。
   - `qdrant-memory-mcp`：owner `cnkang`，仓库 `qdrant-memory-mcp`，
     workflow `publish.yml`，环境 `pypi`。
3. 在提示时批准受保护的 GitHub 环境。版本 tag 必须指向 main 分支的提交，并与包元数据
   一致。发行不能覆盖已有版本。复用已验证的公开 Runtime 0.6.0 文件。
4. 在公开依赖模式下运行分发验收：在新环境中仅使用准确的公开 Runtime PyPI 发行版
   构建并测试 wheel 和 sdist。
5. 确认后创建分发 tag v0.3.1。其 workflow 先构建和测试，再执行受保护的 PyPI 发布，
   核验公开元数据，用官方 publisher 验证，然后用 `github-oidc` 发布 Registry。
6. 核验 PyPI 所有权标记和公开 Registry 条目 `io.github.cnkang/qdrant-memory`
   的 0.3.1 版本。只有在公开端点和公开安装验收确认该发行后，才发布公告。

分发 workflow 有一个仅限 tag 的手动 `registry_only` 重试模式。它下载并验证已发布的
PyPI 文件并对之测试，然后重跑 Registry 校验/发布。此过程不上传 PyPI。普通重试同样
复用已验证的现有 PyPI 版本。包依赖、入口、所有权标记或 Registry payload 不匹配时
拒绝继续。

发布需要受保护的 GitHub 环境，并配置必要审核者和仅限 `v*` tag 的部署策略：Runtime
`pypi`、分发 `pypi` 和 `mcp-registry`。发布前核验这些控制，不要绕过。两个项目都已
有发布版本，应复核现有 Trusted Publisher 和必要审核者，不要创建重复的 publisher。

## 0.3.1 的协同适配器发布

版本组合为 Runtime 0.6.0、Python MCP 0.3.1、通用 Skill 0.4.0、托管 launcher
0.1.0-rc.8、WorkBuddy connector 0.2.5 和 DSH bundle 0.1.6。它们独立发布；候选版本
是否公开，须逐一核验对应端点。

1. 核验已公开的 Runtime 0.6.0 及准确依赖。不要重新创建其 tag，也不要再次发布相同版本。
2. 核验已发布的 `skills-20261105.1` 快照中包含 `qdrant-memory` Skill 0.4.0。本次
   MCP 发布不改 Skill 源码，因此不需要新的 Skills 快照。仅在该源码变更时单独发布快照，
   并将真实提交固定到 connector 和 Codex release metadata。
3. 核验 npm 上的 launcher 0.1.0-rc.8 与 `launcher-source.json` 中的 SHA-512 一致。
   Linux、macOS 和 Windows 的公开验收已在
   [Cross-harness run 41994236149](https://github.com/cnkang/qdrant-memory-mcp/actions/runs/41994236149)
   通过。不要重复发布这个不可变 npm 版本。
4. MCP 0.3.1 的 PR 合并且检查通过后，创建 tag `v0.3.1`。workflow 会先构建并测试发行包，
   再发布到受保护的 PyPI 和 MCP Registry 环境。该 release tag 必须包含修正后的 launcher
   完整性固定值。保留旧 `v0.3.0` tag 不动；它的旧 pin 未通过 WorkBuddy 公开发布门禁。
5. 核验 MCP 0.3.1 已出现在 PyPI 和官方 MCP Registry。最终 npm 包发布前先完成 Python 发布。
6. `v0.3.1` tag 会启动 WorkBuddy draft 资产准备。确认构建和附件成功后，再将 connector
   0.2.5 视为准备就绪。仅在检查首次运行后确有需要时，才通过 `workflow_dispatch` 重跑。
7. 从已合并的 main 创建 `dsh-bundle-v0.1.6`，等待 pack 和测试把 tarball 与 checksum
   附加到 Draft Release。最后通过单独的 npm 网页授权发布
   `@cnkang/qdrant-memory-dsh-bundle`。发布后核验公开版本和完整性，再宣布发布完成。
8. Codex 仓库源 Marketplace 插件独立于 PyPI、MCP Registry 和 npm 发布。0.1.3 候选版固定
   MCP 0.3.1、Runtime 0.6.0 和 Skill 0.4.1 草稿快照。仓库 Marketplace 目录必须包含完整固定版
   Skill 树，构建器会拒绝与 pin 不一致的源码。PR 通过审核并合并后，针对准确的
   `main` 重建源码 ZIP，然后分别针对仓库 Marketplace 源码和这份 ZIP 运行受保护云端验收。
   只有两项验收都为 `PASS`，且结果中的 `plugin_archive_sha256` 与 ZIP 的 SHA-256 一致，
   才能将其保留为发布证据。`codex-ollama-synthetic-result` 工件中的
   `codex-plugin-result.json` 包含两项验收结果和 ZIP SHA-256；单独的
   `codex-plugin-verified-source-<sha>` 工件包含 ZIP 和 `codex-plugin-build.json`。
   即使验收失败，工作流也会上传 ZIP；只有匹配的 `PASS` 结果才能作为归档提交依据，
   并且必须提交同一份 ZIP。验收后不得重新构建。
   `plugins/qdrant-memory`、
   `scripts/build_codex_plugin.py` 或 `docs/codex-plugin-verification.md` 下的内容变更后，
   都要重建 ZIP 并用这份 ZIP 重跑受保护云端验收。公开 GitHub 仓库就是 `cnkang` Codex
   源 Marketplace。OpenAI 公共目录提交是独立流程，此次发布不代表已提交。

## 当前适配器发布状态

截至 2026-12-27：

| 组件 | 已发布版本 | 依赖 |
| --- | --- | --- |
| 托管 Launcher | npm `0.1.0-rc.18`（`latest` 和 `next`） | Runtime 0.8.1、`grpcio==1.86.1` |
| DSH Bundle | npm 和 GitHub 预发行版 `0.2.0-rc.10` | Launcher `0.1.0-rc.18`、Runtime 0.8.1 |
| WorkBuddy 连接器 | GitHub `workbuddy-v0.2.7` | Launcher `0.1.0-rc.16`、Runtime 0.8.0、Skill 0.4.10 |
| Codex 插件 | `cnkang` Marketplace 0.1.5 | MCP 0.4.0、Runtime 0.8.0、Skill 0.4.10 |

WorkBuddy 0.2.8 仍是未发布的草稿。在维护者批准发布后，先核验公开产物，
再更新 `release-channels.json` 中的文档状态以及相关指南的中英文版本。
运行 `python scripts/check_release_pins.py`。更新文档状态不会改变安装固定版本。

## 托管 Launcher 0.1.0-rc.16

以下记录描述 Launcher rc.16 发布时的状态。

[npm rc.16](https://www.npmjs.com/package/@cnkang/qdrant-memory-launcher/v/0.1.0-rc.16)
固定已公开的 Runtime 0.8.0。本次发布使用 `next`，当时 `latest` 为 rc.15。
随后发布的 WorkBuddy 0.2.7 连接器明确使用
[rc.16 不可变收据](../launcher-releases/0.1.0-rc.16.json)。
较早的 WorkBuddy 0.2.6 ZIP 使用 rc.10。DSH Bundle rc.7 使用 rc.15；既有默认
发布预检仍保留 `launcher-source.json` 中的 rc.15。

[三平台验收](https://github.com/cnkang/qdrant-memory-mcp/actions/runs/50261320059)
在 Linux、macOS、Windows 上测试了提交
`cd5f33a38176ce6d3b43769c5817b35bd3ac2a0d` 构建出的同一份包。
[npm 官方包](https://registry.npmjs.org/@cnkang/qdrant-memory-launcher/-/qdrant-memory-launcher-0.1.0-rc.16.tgz)
为 68,634 字节，SHA-256 为
`2e1074dd3def5431d7a874c43cef1da12185d0e85f58c719341ce39c582402b8`，
SHA-512 与收据相符。macOS 匿名空环境安装、DSH 桥接握手、列出四项工具以及
未执行准备时拒绝检索均通过。该公开验收没有创建后端，也没有测试 WorkBuddy 界面。

维护者于 2026-12-18 单次批准发布上述准确产物，接受
[SNYK-PYTHON-HTTPX-23352778](https://security.snyk.io/vuln/SNYK-PYTHON-HTTPX-23352778)
在标准 HTTPX 0.28.1 的剩余风险。三条路径分别经 Runtime 直接引入、Qdrant Client
和 FastEmbed 的 Hugging Face Hub 依赖引入。Runtime 0.8.0 在由其控制的 HTTP
路径上做了防护。默认本地嵌入读取已校验的模型，不走 Hub 下载；显式模型下载有
编码、大小、时间和固定摘要校验。标准 HTTPX 仍然安装，已锁定的 HTTPX2 2.18.1
属于独立依赖。本次批准不改扫描，不适用于后续 Launcher 版本或其他包。

## 适配器附件

[WorkBuddy 适配器](../integrations/workbuddy/README.md)增加一个独立的、由 tag 触发的
只读构建和 Draft Release 附件任务。当固定版本的 launcher 尚未在 npm registry 上以
匹配的 integrity 公开时，该 tag 构建拒绝准备资产。其 ZIP 与校验和文件分别记录
Connector、MCP、Runtime、launcher 完整性以及不可变 Skill 的版本。

[DSH Bundle](../integrations/dsh/bundle/README.md) 的 `dsh-bundle-release.yml`
由 `dsh-bundle-v*` tag 触发。它将 Native 模块与 Bundle 一起暂存，对照已审核的
源码核验内容，生成 tarball 及其校验和，并将两者附加到 Draft Release。
**此工作流不会发布到 npm。**

请勿推荐或重复使用 npm Bundle `0.2.0-rc.6`。公开 tarball
（SHA-256：`96a17cda9af31b3204a71e4587cdbfddaa7b1d1bd384ba86009e8bebbb641cea`）
缺少 `package/native/index.js`，即使是 Legacy 模式也需要该文件。直接打包源码
目录会遗漏位于同级目录的 Native 模块，但这不能证明当初发布时使用了哪条命令。

另行获准发布 `@cnkang/qdrant-memory-dsh-bundle` 的**新版本**时：

1. 只使用与审核提交对应的 Draft tarball，不要从目录发布或重新打包。
   `prepack` 仅防止意外打包，`--ignore-scripts` 可以绕过它。仅由标准 Python
   打包脚本在暂存全部六个文件后使用此选项。
2. 在对应提交上，对照已批准的 Draft 校验和核验 tarball，不要用待测下载自行
   计算的值代替批准值。在可信暂存目录中直接重定向普通文件；验证器不接受
   文件名、管道或终端输入。工具链不同可能改变 gzip 字节，即使包内文件未变：

   ```sh
   test -f "$TGZ" && test ! -L "$TGZ" &&
     python scripts/pack_dsh_bundle.py --verify-archive "$APPROVED_SHA256" < "$TGZ"
   ```

3. 维护者须另行批准发布这些确切字节。推荐安装或更新 npm 标签前，从公开
   registry 重新下载固定的新版本，核验 `dist.integrity`，再用**同一批准值**
   重复上述检查。在隔离环境中使用固定的宿主依赖验证下载包能否正常加载。
   任何不匹配或启动失败都必须停止。仅有本地构建或 registry 完整性通过并不足够。

保持现有受保护 PyPI/Registry 环境、OIDC 门禁和公开验收不变。适配器 workflow 不上传
PyPI 或 Registry 条目。不回溯改造已有发行。手动发布对应 Draft 之前，先等待发布和
适配器准备 workflow。不可变发行要求在发布前完成附件。按 tag 的并发控制串行化附件
运行，且现有 publish.yml 从不写 Releases。

重跑复用匹配的字节。资产冲突或已发布发行缺少资产即拒绝继续。保留 tag/资产，改用
新的已批准发行版，而不是覆盖资产、移动 tag 或重新上传 PyPI 版本。Draft 创建和附件
准备不会取代维护者的发布决定。

该 tag 的 WorkBuddy 构建测试已安装的候选版本，允许在 PyPI 批准前准备 Draft 附件。
它不要求 PyPI 上已存在未公开版本。受保护的 publisher 仍要求在发布后通过公开 uvx
验收。当准确版本可用时，预览要求公开 uvx；否则明确记为 NOT VERIFIED。

2026-10-13 核验的官方参考：

- [发布快速入门](https://github.com/modelcontextprotocol/registry/blob/main/docs/modelcontextprotocol-io/quickstart.mdx)
- [包类型](https://github.com/modelcontextprotocol/registry/blob/main/docs/modelcontextprotocol-io/package-types.mdx)
- [server.json](https://github.com/modelcontextprotocol/registry/blob/main/docs/reference/server-json/generic-server-json.md)
- [官方要求](https://github.com/modelcontextprotocol/registry/blob/main/docs/reference/server-json/official-registry-requirements.md)
- [GitHub Actions/OIDC](https://github.com/modelcontextprotocol/registry/blob/main/docs/modelcontextprotocol-io/github-actions.mdx)

当前 schema 为 2025-12-11。PyPI 所有权验证检查包描述中的
`mcp-name: io.github.cnkang/qdrant-memory`。CLI 名称与 PyPI 标识一致，uvx 可直接运行
它。`mcp` 仍为必需的位置参数，可选 `--home` 位于其前。profile 配置承载模型/维度/
作用域，因此仅靠环境变量声明无法初始化服务器。凭据没有默认值或已提交的值。

官方 publisher v1.8.1 的帮助列出 `validate`，但执行时报 `Unknown command: validate`。
改为在固定源码提交 `11b7b0e274d518b6f449c5ee3518a6151d9848b9` 构建官方 CLI。不要把
旧二进制的误导性零退出状态当作验证通过。官方验证器使用 Registry 校验端点，本地
内置 schema 校验是其补充。
