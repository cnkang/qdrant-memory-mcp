# One memory core, three host integrations

Qdrant Memory uses one Python Runtime for embeddings, Qdrant storage, identity,
scope, WriterLease, ledger and recovery. Hermes uses it through its native
plugin. WorkBuddy and DeepSeek Harness (DSH) use the same four explicit MCP tools.
The [canonical Skill](https://github.com/cnkang/skills/tree/main/qdrant-memory)
provides shared instructions and host-specific references.

```mermaid
flowchart TD
  R[Shared Python Runtime] --> H[Hermes native plugin]
  R --> M[Python stdio MCP]
  M --> W[WorkBuddy adapter]
  M --> D[Official DSH MCP client]
  L[Optional managed Python and model preparation] --> M
  S[Canonical Skill] --> H
  S --> W
  S --> D
```

The published Node launcher provisions a private Python environment and verified
CPU embedding model, then forwards requests to the Python server. It does not
implement memory operations or write directly to storage. It shares program
and read-only model files between WorkBuddy and DSH, with separate data profiles.
Its tool catalogue is checked against the Runtime before enabling operations.

See the [Python-versus-Node decision](adr/0001-python-runtime-and-node-launcher.md):
Node improves installation on supported hosts. It does not replace the shared
Python memory engine or require existing Python users to migrate.

WorkBuddy owns its connector metadata, managed Node declaration, connection
timeout and credential form. Its managed connection prepares the backend after
the MCP handshake. Tools report preparation errors until ready. Writes are never
queued during installation. DSH uses a separate preparation step, so its
temporary probe, reconnect and plugin unload do not run installers. Its overlay
uses the official MCP client and preserves the host's tool permissions,
cancellation and reconnect policy. Hermes lifecycle remains native.

## Profiles and sharing

| Interface | Default memory location |
| --- | --- |
| Hermes | Existing Hermes profile. Unchanged |
| Published standalone MCP | `~/.qdrant-memory`. Unchanged |
| DSH Python overlay | `~/.qdrant-memory-dsh` |
| Managed WorkBuddy | `<managed-root>/profiles/workbuddy/local` |
| Managed DSH | `<managed-root>/profiles/dsh/local` |

The managed root is `~/Library/Application Support/qdrant-memory-managed` on
macOS, `%LOCALAPPDATA%/qdrant-memory-managed` on Windows, and
`${XDG_DATA_HOME:-~/.local/share}/qdrant-memory-managed` on Linux.
`QDRANT_MEMORY_MANAGED_ROOT` can select an explicit absolute root for isolated
testing. It never redirects Hermes or the published standalone default.

Cross-host sharing is an explicit operator operation. Do not open an embedded
directory concurrently, even for reads. Local WriterLease protects one profile.
It does not coordinate separate ledgers on different machines. Remote Qdrant
also requires compatible collection identity, scope, embedding fingerprint and
one supported ledger owner. Multi-writer cloud sharing is not certified here.
Never remove locks or change fingerprints to force compatibility.

## Versions and availability

| Component | Pin | Availability |
| --- | --- | --- |
| Python MCP | 0.4.0 | Public release pins Runtime 0.8.0; 0.3.7 remains available |
| Runtime | 0.8.0 | Public PyPI release pinned by Python MCP 0.4.0 and Launcher rc.16 |
| Latest Runtime | 0.8.1 | Public GitHub and PyPI release; also selected by the official Hermes Plugin Catalog. Requires Hermes 1.0.1 or later for native use |
| Node launcher | 0.1.0-rc.18 | Public npm prerelease on `latest` and `next` with Runtime 0.8.1. Published DSH Bundle rc.10 and the unpublished WorkBuddy 0.2.8 draft use rc.18. Published WorkBuddy 0.2.7 and DSH Bundle rc.8 use rc.16 with Runtime 0.8.0. The Launcher source on `main` remains 0.1.0-rc.16. |
| DSH bundle | 0.2.0-rc.10 | Published npm prerelease for DSH `0.3.0-rc.3` and `0.3.0-rc.4`. BLOCKED: the deprecated npm `@cnkang/qdrant-memory-dsh-bundle@0.2.0-rc.6` lacks `native/index.js` and cannot load. See the [DSH guide](dsh-integration.md). |
| Bootstrap | uv 0.13.1 / Python 3.11.15 | Fixed platform artifacts, verified uv hash |
| Codex plugin | 0.1.5 | Installable from the `cnkang` Marketplace at `118543bdb760d88ca0cf687c85bac032f29f68a3`; MCP 0.4.0, Runtime 0.8.0, Skill 0.4.10. OpenAI public directory: `NOT_SUBMITTED` |
| WorkBuddy connector | 0.2.7 | Published GitHub release with Launcher rc.16, Runtime 0.8.0 and Skill 0.4.10. The 0.2.8 draft is unpublished |
| Canonical Skill | 0.4.11 | Published snapshot [`skills-20261220.1`](https://github.com/cnkang/skills/releases/tag/skills-20261220.1). Published Codex 0.1.5 and WorkBuddy 0.2.7 embed Skill 0.4.10 from Git commit `85f50ff8a880538031f27cab42c9976f571f9b2b`; Skill 0.4.10 was subsequently published in `skills-20261219.1`. DSH users install the optional Skill separately. |
| DSH contract-test packages | 0.3.0-rc.3 | Exact npm test pins and lockfile for the Python/uvx overlay and the default contract tests. A separate lane tests DSH `0.3.0-rc.4`; the Bundle supports both, see [Supported DSH version](dsh-integration.md#supported-dsh-version) |

Launcher rc.18 selects Runtime 0.8.1 and fixes the grpcio advisory with
`grpcio==1.86.1`. Launcher rc.16 selects Runtime 0.8.0 with official FastEmbed 0.9.1 and Pillow
13.0.0. It runs the standalone MCP entrypoint, not Hermes' native
MemoryProvider. Publishing a new Launcher does not repin an existing adapter.
See the [Launcher release evidence](publishing.md#managed-launcher-010-rc16)
for package identity and the HTTPX release decision.

The managed installer verifies its uv executable and public Runtime wheel
before execution. uv verifies its managed Python artifacts. Runtime verifies
the CPU model files. Python dependencies are version and hash locked, and
installed as wheels without source builds. Program
directories include the lock digest, so dependency changes cannot silently reuse
another environment. Existing profiles retain their model-cache settings across
program upgrades. Native platform automation and Marketplace/real-host acceptance
are separate gates. A release candidate is not a Marketplace acceptance claim.

Publish compatible shared components first, then pin adapters independently.
No existing Hermes user needs to upgrade for these opt-in adapters.

## Native DSH plugin decision

MCP plus the canonical Skill supports explicit durable memory without duplicating
the storage engine. The published DSH Bundle also includes an opt-in Cordis
lifecycle adapter. Its default `legacy` mode provides explicit MCP tools only.
Automatic capture, recall and injection are experimental previews, disabled by
default, and require an Owner mode. These adapters use supported Runtime
interfaces, effect-scoped cleanup and host authorization. They do not replace
AgentLoop or alter Hermes `sync_turn()` / `prefetch()`.
See the [DSH integration guide](dsh-integration.md).
