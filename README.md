# Qdrant Memory MCP

**One Memory. Multiple Agents. No Lock-in.**

For Codex and other non-Hermes agents, the primary path is the public stable
stdio MCP distribution. Start with the [quickstart](docs/quickstart.md)
([中文](docs/quickstart.zh-CN.md)). The published distribution is
`qdrant-memory-mcp==0.4.0` with Runtime 0.8.0 and four explicit memory tools. Hermes users should start with the official
[native Plugin Catalog](https://github.com/NousResearch/hermes-agent/blob/main/plugin-catalog/qdrant-memory.yaml)
and its [installation guide](https://github.com/cnkang/hermes-plugin-qdrant-memory/blob/main/INSTALL.md).

The 0.4.0 client argument prefix is
`["--from", "qdrant-memory-mcp==0.4.0", "qdrant-memory-mcp"]`.

Durable, portable, and permission-aware memory for AI agents — distributed as
an MCP adapter over the Qdrant Memory Runtime.

For shared production deployments, read the [deployment security guide](docs/shared-deployment-security.md). Owner-only database write credentials are required independently of MCP grants. Configure destination protection and shared doctor before deployment. See the [Owner support record](docs/universal-owner-status.md) for support limits.

## One Memory, Multiple Agents — opt-in shared owner

The Runtime offers an opt-in single-owner service and stdio bridge. See [shared integration guide](integrations/shared/README.md). Private defaults are unchanged. Native Provider automatic shared extraction requires an explicitly enabled Owner and approved capture rules.

<!-- mcp-name: io.github.cnkang/qdrant-memory -->

A [WorkBuddy connector](integrations/workbuddy/README.md) and a
[DeepSeek Harness bundle](integrations/dsh/bundle/README.md) reuse this stdio
MCP, the managed launcher and the canonical Skill.

[简体中文](README.zh-CN.md)

## Published paths and verification

| Path | Published artifact and pin | Current status and acceptance boundary |
|---|---|---|
| [Hermes Native Provider](docs/hermes-compatibility.md) | Official Hermes Plugin Catalog 0.8.1 at [`7d015a3892fa865d9c0e22700c8576e9575681c3`](https://github.com/cnkang/hermes-plugin-qdrant-memory/commit/7d015a3892fa865d9c0e22700c8576e9575681c3) | Requires Hermes 1.0.1 or later. The live Catalog and Hermes 1.1.2 bundled catalog select 0.8.1; the bundled fallback catalog in Hermes 1.0.1 selects 0.7.3. |
| [Stable stdio MCP](docs/quickstart.md) | PyPI `qdrant-memory-mcp==0.4.0`, Runtime 0.8.0 | 0.4.0 is publicly available and is the active latest entry in the [MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.cnkang%2Fqdrant-memory/versions/0.4.0). Release acceptance uses isolated profiles and a deterministic embedding fixture. This does not establish every live model/provider combination. |
| [Codex plugin](plugins/qdrant-memory/README.md) | cnkang Marketplace 0.1.5 at [`118543bdb760d88ca0cf687c85bac032f29f68a3`](https://github.com/cnkang/qdrant-memory-mcp/tree/118543bdb760d88ca0cf687c85bac032f29f68a3/plugins/qdrant-memory); MCP 0.4.0, Runtime 0.8.0 (`144f3b716aa953c6a7c5e3bf0d5a1e47960bba56`), Skill 0.4.10 (`85f50ff8a880538031f27cab42c9976f571f9b2b`) | Exact CLI and protected source/ZIP Cloud acceptance passed. Not submitted to the OpenAI public plugin directory (`NOT_SUBMITTED`); Desktop GUI and native-memory adoption remain unverified. |
| [DSH Bundle](docs/dsh-integration.md) | Published npm and GitHub prerelease `0.2.0-rc.10` supports DSH `0.3.0-rc.3` and `0.3.0-rc.4`; launcher 0.1.0-rc.18, Runtime 0.8.1. **BLOCKED:** `@cnkang/qdrant-memory-dsh-bundle@0.2.0-rc.6` lacks `native/index.js`. | Isolated installation, rollback and removal passed on both supported DSH versions. Protected live-model/Cloud and Desktop GUI acceptance remain incomplete. |
| [WorkBuddy connector](integrations/workbuddy/README.md) | GitHub release `workbuddy-v0.2.7`; launcher 0.1.0-rc.16, Runtime 0.8.0, Skill 0.4.10 | Exact-tag packaging and protocol gates passed. Marketplace GUI import, clean-machine provisioning and full application restart remain unverified. 0.2.8 is an unpublished draft. |
| [Managed launcher](docs/desktop-only-compatibility-and-upgrade.md#managed-launcher-versions-and-installation) | npm `latest` and `next`: `0.1.0-rc.18`, Runtime 0.8.1 | Published prerelease. Each adapter retains its own Launcher pin. |
| [Agent Skill](https://github.com/cnkang/skills/tree/skills-20261220.1/qdrant-memory) | Skill 0.4.11 in [`skills-20261220.1`](https://github.com/cnkang/skills/releases/tag/skills-20261220.1) | Optional usage guidance. Codex and WorkBuddy embed their own pinned Skill snapshots. |

Distribution status was checked on 2026-12-30. The host adapters keep independent
versions. A published prerelease is installable, but publication does not imply
model, Cloud, Desktop or marketplace acceptance. See each linked host guide and
its evidence before choosing an adapter. `release-channels.json` records this
documentation snapshot.

The latest published Runtime is
[0.8.1](https://github.com/cnkang/hermes-plugin-qdrant-memory/releases/tag/v0.8.1).
MCP 0.4.0 continues to install Runtime 0.8.0. Checked on 2026-12-30:
development commit
[`076c4b8`](https://github.com/cnkang/hermes-plugin-qdrant-memory/commit/076c4b876b3b7eb0b3724b0a49dfed25c0aaf15f)
contains unpublished changes, including FastEmbed 0.10.0, which changes the CPU
embedding fingerprint, and a shared HTTP response helper. Published Runtime
0.8.1 uses FastEmbed 0.9.1 for its local extra. Checked on 2026-12-30:
development commit
[`930c004`](https://github.com/cnkang/qdrant-memory-mcp/tree/930c0043ac35080bb2605c963dd30f53ec5c76a1)
contains the unpublished WorkBuddy 0.2.8 draft and older Launcher source
(0.1.0-rc.16); the latest public Launcher is 0.1.0-rc.18. Install exact published
versions rather than assuming that `main`, a Git tag or a catalog entry selects
the same artifact.

Persistent, scoped memory for AI agents through four explicit **stdio MCP** tools.
This repository distributes the existing [Python Runtime](https://github.com/cnkang/hermes-plugin-qdrant-memory).
Its metadata-only wheel contains no Python business implementation. The console
script points directly to `qdrant_memory.standalone:main` and depends on
`hermes-plugin-qdrant-memory[mcp]==0.8.0`.

See [0.4.0 release notes](docs/releases/0.4.0.md) for the Runtime pin and upgrade guidance.

MCP 0.4.0 was published on 2026-12-18 to
[GitHub](https://github.com/cnkang/qdrant-memory-mcp/releases/tag/v0.4.0),
[PyPI](https://pypi.org/project/qdrant-memory-mcp/0.4.0/) and the official
MCP Registry as `io.github.cnkang/qdrant-memory`. The Registry entry describes
the same PyPI stdio package. A Registry listing does not verify one-click
installation from another catalog.

**Versions:** MCP distribution 0.4.0 pins Runtime 0.8.0, which supports MCP
Python SDK 1.x and 2.x (`mcp>=1.30,<3`). The four scoped tools and stdio
launch arguments are the same for both SDK majors. The commands below use
these exact versions. Release
artifacts are available through the [distribution PyPI page](https://pypi.org/project/qdrant-memory-mcp/)
and [Runtime PyPI page](https://pypi.org/project/hermes-plugin-qdrant-memory/).
See [release checklist](docs/publishing.md) for the publishing sequence.
The [optional isolated SDK 2.x setup](docs/releases/0.4.0.md#optional-isolated-stdio)
uses a dedicated venv. It does not change the default entry point or Hermes requirements.

Runtime, [optional Agent Skill](https://github.com/cnkang/skills/tree/skills-20261220.1/qdrant-memory)
and MCP distribution versions are independent. The Skill is usage guidance,
not a runtime dependency. Hermes retains its native MemoryProvider, automatic
extraction and prefetch. Ordinary MCP performs only explicitly requested memory
operations. It does not automatically extract every conversation turn.

The optional Skill 0.4.11 can be installed with the
[Skills installer](https://github.com/cnkang/skills#install-one-or-several-skills)
(`npx skills@1.12.2 add cnkang/skills --skill qdrant-memory -a codex`; Node.js
22.20.0 or later). That installer reads the Skills repository's default branch;
use the published snapshot above for an exact revision. Loading a Skill only
guides the agent and does not install a Runtime or enable automatic memory.

## Harness support matrix

Verification levels: configuration example only, protocol-level tested, official
SDK/CLI tested, real host tested, real desktop GUI tested, not verified.

| Integration type | Behavior |
|---|---|
| Native Provider | Hermes owns automatic extraction and prefetch through the native plugin. |
| Automatic lifecycle adapter | Separate host hooks capture or recall memory when enabled. |
| Explicit MCP tools | The agent calls search, add, update or delete when requested. |
| Skill-assisted use | Optional instructions guide the agent; the Skill does not run memory operations itself. |
| Experimental preview | Opt-in source or prerelease feature with limited acceptance. |

| Host | Native Provider | Explicit MCP tools | Automatic capture | Automatic recall | Shared Owner | Remote access | Verification |
|---|---|---|---|---|---|---|---|
| Hermes | Yes | Yes (via standalone) | Yes | Yes | Opt-in | Yes | Native Provider; official Plugin Catalog 0.8.1, Hermes 1.0.1 or later |
| OpenCode | No | Yes | No | No | Via Owner | Yes | OpenCode 2.5.1 registration, connection and scope checks passed with Runtime 0.8.0 in [Linux CI](https://github.com/cnkang/qdrant-memory-mcp/actions/runs/51027798454); desktop GUI verification pending |
| Pi | No | Yes | Opt-in adapter | Opt-in adapter | Via Owner | Yes | Pi 1.10.0 discovery and Hermes-to-Pi handoff passed with Runtime 0.8.0 and deterministic models in the same Linux CI run; user interface verification pending |
| DeepSeek Harness | No (lifecycle adapter) | Yes (Bundle default or Python overlay) | Opt-in preview | Opt-in preview | Via Owner | Yes | Bundle `0.2.0-rc.10` published for DSH `0.3.0-rc.3` and `0.3.0-rc.4`; real model/Cloud/Desktop acceptance incomplete |
| WorkBuddy | No | Yes (connector) | No | No | Via Owner | Yes | Connector 0.2.7 packaging/protocol passed; GUI Marketplace, clean-machine and restart unverified |
| Codex | No | Yes | No | No | Via Owner | Yes | cnkang Marketplace 0.1.5; real CLI and protected Cloud passed; OpenAI directory not submitted; Desktop GUI verification pending |
| Codex lifecycle adapter | No | Uses the separate main plugin | Experimental preview | Experimental preview | Optional Owner path | Optional Owner path | Manually installed experimental 0.2.2; Desktop GUI verification pending |
| VS Code Copilot | No | Yes (four MCP tools) | No | No | Via Owner | Yes | [CI config/protocol PASS](https://github.com/cnkang/qdrant-memory-mcp/actions/runs/44061227907); Copilot CLI 1.0.112 and VS Code 1.146.0 desktop results are from earlier MCP versions; GitHub Registry one-click install NOT VERIFIED |
| Claude Code and other stdio clients | No | Configuration example | No | No | Via Owner | Configuration example | Protocol compatibility only; not verified |

Shared Owner and remote access in this table describe available interfaces.
Each shared operation requires an active grant. A configuration example does
not establish that a host has been tested.

This distribution does not auto-extract conversations for any MCP host. Automatic
capture and recall require a native provider or a lifecycle adapter. DSH automatic
features are opt-in previews, not part of the Python overlay. Full
live-model/Cloud and Desktop GUI acceptance remain pending.
See the [Codex validation record](docs/codex-plugin-verification.md) for the
tested CLI, source revisions and model providers; desktop GUI and native-memory
adoption are separate verification boundaries.
Hermes is the primary integration. The other harness integrations receive
maintenance only.

## Stable stdio installation

Follow the [fixed-version quickstart](docs/quickstart.md)
([中文](docs/quickstart.zh-CN.md)) for environment checks, the dedicated
profile, `init`, `doctor`, model reuse, client configuration and tool-level
write/search/reconnect verification. Complete package preparation and profile
checks in a terminal before connecting the host; the client connection must
not be used to install, download models, initialize an existing collection or
migrate data. Hermes profiles should use the native provider documented in the
[Runtime installation guide](https://github.com/cnkang/hermes-plugin-qdrant-memory/blob/main/INSTALL.md).
Do not register an additional Qdrant MCP server in the same Hermes profile by default.

The commands below target the published `qdrant-memory-mcp==0.4.0`, available
on PyPI and the MCP Registry.

Qdrant embedded, self-hosted server and Cloud, plus Ollama and OpenAI-compatible
embeddings, are configured in the Runtime's [configuration reference](https://github.com/cnkang/hermes-plugin-qdrant-memory/blob/main/docs/configuration.md).
Keep credentials in operator environment variables (`QDRANT_API_KEY`,
`EMBEDDING_API_KEY`, or configured names). Never commit their values.
Initialization against an existing collection requires explicit operator choice.
Do not use a production destination for a first test.

## Connect a client

Codex `config.toml` example:

```toml
[mcp_servers.qdrant_memory]
command = "uvx"
args = ["--from", "qdrant-memory-mcp==0.4.0", "qdrant-memory-mcp", "--home", "/path/to/profile", "mcp"]
```

The [Codex plugin](plugins/qdrant-memory/README.md) also registers an MCP server.
Choose either the plugin or manual registration for a given Codex setup.

OpenCode V1 `opencode.json` example:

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

OpenCode V2, including the 2.5.1 CLI used in CI, uses `mcp.servers`:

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

Pi 1.10.0 provides `pi mcp add`:

```sh
pi mcp add qdrant-memory -- uvx --from qdrant-memory-mcp==0.4.0 qdrant-memory-mcp --home "/path/to/profile" mcp
pi mcp list
```

Older Pi versions need an upgrade or a separately installed MCP extension that
accepts the same command and arguments. The optional
[Pi Owner lifecycle adapter](integrations/pi/README.md) is a separate installation.
For VS Code Copilot and Copilot CLI, use the [VS Code Copilot quickstart](docs/quickstart.md#vs-code-copilot).

These are configuration examples. Protocol acceptance tests use the official
Python MCP SDK. Host-specific evidence
is recorded separately in the [architecture and support boundaries](docs/cross-harness-architecture.md)
and the Runtime's [client evidence and limits](https://github.com/cnkang/hermes-plugin-qdrant-memory/blob/main/docs/mcp.md).

## Tools and boundaries

| Tool | Input | Result |
|---|---|---|
| `qdrant_memory_search` | `query`, optional `category` | Scoped memories with IDs, scores and provenance |
| `qdrant_memory_add` | `text` | Durable memory ID |
| `qdrant_memory_update` | exact `id`, replacement `text` | Scoped replacement |
| `qdrant_memory_delete` | exact `id` | Scoped deletion |

Scope is fixed by the operator's profile (`user_id`, `agent_id`). Model inputs
and MCP client identity cannot override it. Knowing an ID does not grant access.
Migration, export, reset and bulk deletion remain trusted operator CLI commands.
See [standalone maintenance](https://github.com/cnkang/hermes-plugin-qdrant-memory/blob/main/docs/standalone.md).
No resources or prompts are advertised. This is a local subprocess, with no
public HTTP/SSE listener or remote authentication service. Stdout is reserved
for protocol messages, with sanitized diagnostics on stderr.

Data flows from client → Runtime → embedding provider → Qdrant and the local
SQLite ledger. With local Ollama and embedded Qdrant, memory processing stays
local. Cloud embedding receives memory/query text, and cloud Qdrant receives
vectors and stored payloads. The client/model may also receive recalled text.
The operator must authorize retention and access and protect the profile files.

One writer lease coordinates a profile/destination. Do not overlap MCP, CLI
or Hermes processes writing to it. Separate profiles or machines do not provide
a distributed lock. This package does not support uncoordinated multiprocess
writes, auto-extraction, an HTTP transport, or implicit credential discovery
from Hermes. It preserves the Runtime's ledger, IDs and recovery semantics.

## Concepts and evidence

- Sharing vs Portability vs Backup: [Runtime portability guide](https://github.com/cnkang/hermes-plugin-qdrant-memory/blob/main/docs/portability.md)
- Cross-harness architecture: [docs/cross-harness-architecture.md](docs/cross-harness-architecture.md)
- Shared Owner status: [docs/universal-owner-status.md](docs/universal-owner-status.md)
- Validation limits: [docs/dsh-validation.md](docs/dsh-validation.md)

Validation reports apply to their recorded versions, workloads and host
environments. Short protocol or cloud runs do not establish 24-hour acceptance
for a new release.

## Verification and development

CI builds wheel/sdist, checks metadata and ownership marker. It runs installed
protocol tests with temporary profiles, embedded Qdrant and a deterministic
loopback embedding fixture on Linux/macOS/Windows, Python 3.11 and 3.14.
No test connects to personal Qdrant, Hermes profiles or memory data. These tests
cover initialize, discovery, four tools, persistence, recovery, scope isolation,
error redaction and protocol stdout. Provider/cloud compatibility evidence
belongs to the [Runtime](https://github.com/cnkang/hermes-plugin-qdrant-memory/blob/main/docs/validation.md).

CI downloads the public Runtime wheel and verifies its SHA-256 against
`runtime-source.json`. It does not fall back to a source build. The release
workflow independently checks the installed publication from PyPI.

See [CI and dependency maintenance](docs/ci.md), [publishing](docs/publishing.md), [architecture](docs/architecture.md), and
the optional [Skill](https://github.com/cnkang/skills/tree/skills-20261220.1/qdrant-memory).

### Contributing

Use disposable profiles and synthetic data. Update both English and Chinese
documentation when changing installation instructions, and record user-visible
changes in the [changelog](CHANGELOG.md). Preserve historical release and
validation records. Run `python scripts/check_release_pins.py` to check
documentation against the recorded release metadata.

## Dependency boundary

The runtime dependency is only `hermes-plugin-qdrant-memory[mcp]`. The sdist includes the
Python acceptance tests, apart from harnesses that need an external Runtime checkout, DSH
client assets, or Node fixtures the sdist does not carry; selected harness lockfiles and
Node-only `.mjs` tests are excluded. The wheel remains metadata-only. Development
dependencies are declared under `[project.optional-dependencies].dev` and are not installed
for end users.

## WorkBuddy and DeepSeek Harness

Use the [WorkBuddy connector](integrations/workbuddy/README.md) or the
[DSH installation guide](docs/dsh-integration.md) for explicit durable memory.
Both reuse the Python Runtime, the four MCP tools and the canonical Skill. The published [managed launcher](docs/desktop-only-compatibility-and-upgrade.md#managed-launcher-versions-and-installation) prepares private Python
and CPU-model dependencies with Node.js. Thus, the managed routes do not require a
system Python, uvx or Ollama installation. DSH Bundle `0.2.0-rc.10` is published
and installable on its supported DSH versions; only the deprecated `0.2.0-rc.6`
is blocked. The separate Python/uvx overlay requires its own setup. Existing Hermes profiles
and defaults are unchanged. See [architecture and version matrix](docs/cross-harness-architecture.md)
and [validation limits](docs/dsh-validation.md).
