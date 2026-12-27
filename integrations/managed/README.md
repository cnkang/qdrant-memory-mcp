# Managed Qdrant Memory launcher

The launcher installs a private Python environment, a pinned Runtime and a
verified multilingual CPU embedding model. WorkBuddy and DeepSeek Harness use
separate embedded memory profiles. Existing Hermes installations keep their
configuration and data.

As of 2026-12-27, the latest published Launcher is
[`0.1.0-rc.18`](https://www.npmjs.com/package/@cnkang/qdrant-memory-launcher/v/0.1.0-rc.18)
on npm `latest` and `next`. It installs Runtime 0.8.1 and locks
`grpcio==1.86.1`. DSH Bundle `0.2.0-rc.10` and the unpublished WorkBuddy 0.2.8
draft select it. Launcher `0.1.0-rc.17` also installs Runtime 0.8.1 but locks
`grpcio==1.84.0`.

| Launcher | Runtime | Used by |
| --- | --- | --- |
| `0.1.0-rc.18` | `0.8.1` | Published DSH Bundle `0.2.0-rc.10`; WorkBuddy 0.2.8 draft |
| `0.1.0-rc.17` | `0.8.1` | npm-only DSH Bundle `0.2.0-rc.9` |
| `0.1.0-rc.16` | `0.8.0` | Published WorkBuddy 0.2.7; previous DSH Bundle `0.2.0-rc.8` |
| `0.1.0-rc.15` | `0.7.3` | Earlier public Launcher retained in `launcher-source.json` for existing checks |

These published versions are prereleases. Marketplace installation and desktop
acceptance are tracked separately for each operating system.

## Install and prepare

For a new installation with a client that already supplies Node.js 20 or newer:

```sh
npm install --global @cnkang/qdrant-memory-launcher@0.1.0-rc.18
qdrant-memory-launcher prepare dsh
qdrant-memory-launcher mcp dsh
```

The Launcher source in this checkout remains `0.1.0-rc.16` with Runtime 0.8.0.
Use that matching Launcher for published WorkBuddy 0.2.7 or an existing
installation that retains Runtime 0.8.0:

```sh
npm install --global @cnkang/qdrant-memory-launcher@0.1.0-rc.16
qdrant-memory-launcher prepare dsh
qdrant-memory-launcher mcp dsh
```

Preparation needs network access and may take several minutes. It downloads
private Python dependencies and about 252 MB of model artifacts. No system
Python, uv/uvx, Ollama or Qdrant Server is required. The local preset needs no
API keys. DSH must finish preparation before you enable the MCP connection.
Its temporary MCP probe never runs installation.

WorkBuddy's managed Connector declares Node.js 20 and requires WorkBuddy
5.0.0 or newer. It runs `mcp workbuddy --auto-setup`. Installing that connection
authorizes downloads and creation of its private profile.

## First connection and recovery

The four tools appear while preparation runs. A connection indicator means the
MCP transport is available. It does not mean the memory backend is ready.
During preparation, tool calls report that no operation occurred. Wait before
asking the agent to save a fact. Writes are never queued.

After an ordinary network interruption, check the connection and available disk
space, then disconnect and reconnect WorkBuddy to retry. DSH users should run
`qdrant-memory-launcher prepare dsh` again before reconnecting. A failed setup
does not reset memory data. Preparation does not retry downloads indefinitely.

If a save, update or delete was interrupted after dispatch, search for the
affected memory and check its ID before repeating it. Reconnection never
automatically repeats a write.

A busy-profile error means another process owns that profile. Close that
connection normally. Never remove data locks to force a second writer.

## Storage and upgrades

The default root is `qdrant-memory-managed` under:

| System | Data directory |
| --- | --- |
| macOS | `~/Library/Application Support` |
| Windows | `%LOCALAPPDATA%` |
| Linux | `$XDG_DATA_HOME` or `~/.local/share` |

Program environments live under
`programs/<runtime-revision>/<dependency-lock-prefix>/<platform-arch>/env/`;
the revision is the Runtime source commit and the lock prefix is the first 12
characters of the dependency digest. The CLI executable is `bin/qdrant-memory`
on macOS and Linux or `Scripts/qdrant-memory.exe` on Windows. Models live under
`models/`, and host data under `profiles/workbuddy/local/` or
`profiles/dsh/local/`.
The optional `QDRANT_MEMORY_MANAGED_ROOT` must be an absolute path.
Program versions and dependency locks select separate installation directories.
Existing profiles retain their model-cache settings during an upgrade.

Disconnect the client before upgrading or using maintenance commands.
Uninstalling the npm package removes the launcher. It does not remove profiles
or models. Back up the profile before a rollback and retain the same embedding
pipeline. Do not copy a running embedded store or automatically migrate it.

After an unexpected OS shutdown or force-killed installation, a provisioning
lock may require operator assistance. Confirm that the installer and its child
processes have stopped before inspecting only that program's
`.provision.lock`. Do not remove profile files or Runtime data locks.

## Package integrity

The launcher contains no third-party JavaScript dependencies or downloaded
models. It verifies bootstrap and public Runtime wheel bytes before execution.
All Python dependencies are pinned with hashes and installed as wheels. No
dependency source code is compiled. Runtime verifies model revisions and artifacts.

Pillow stays at 13.0.0. Official FastEmbed 0.9.1 supports Pillow 13 and is
installed from the hash-pinned upstream wheel. Preparation no longer downloads
or executes a compatibility builder. `uv pip check` and CPU model acceptance
remain required. Existing profiles and model caches are retained.

Runtime 0.8.0 and 0.8.1 allow 15 minutes per model file and 30 minutes for all network
downloads during explicit preparation. The launcher allows 40 minutes for
profile/model setup, while bootstrap and
dependency subprocesses keep their separate 10-minute bounds. Cold/public npm
CI jobs allow 90 minutes for installation and actual CPU acceptance. Size and
hash checks remain mandatory; a longer wait never marks a partial cache ready.
Public npm acceptance allows 60 minutes to become ready. MCP initialize and
tool discovery retain their 60-second handshake budget while preparation runs
in the background.

FastEmbed 0.9.1 has a different pipeline identity from the former 0.9.0
compatibility build. New installations use a version-qualified model-cache
directory. Existing profiles retain their original cache path and are not
silently upgraded or relabelled. An old CPU profile can therefore refuse setup
with the new Runtime. Keep its previous launcher available. For an authorized
upgrade, export through the old Runtime, choose a new managed root/profile and
collection, import with re-embedding and verify before switching clients.
Retain the old store and cache for rollback. Never edit ready markers, stored
fingerprints or ownership records to force compatibility.

`runtime.json`, `requirements.lock` and `bootstrap.mjs` record the exact
versions and integrity checks. In this checkout those files describe Launcher
`0.1.0-rc.16`. Published Launcher `0.1.0-rc.18` retains FastEmbed 0.9.1 and
Pillow 13.0.0 and updates grpcio. See [third-party notices](THIRD_PARTY_NOTICES.md).
The private MCP SDK uses HTTPX2 2.18.1, which includes the
[upstream redirect fix](https://github.com/pydantic/httpx2/security/advisories/GHSA-5r6f-m46c-mphm).
The launcher continues to use the Runtime's compatible local stdio entry point.
Runtime and qdrant-client still install standard HTTPX; the HTTPX2 update does
not fix standard HTTPX or change the transport used by those dependencies.

Installer subprocesses receive a restricted environment without service keys.
MCP stdout carries only protocol messages.
