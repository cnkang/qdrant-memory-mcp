# Qdrant Memory Bundle for DeepSeek Harness

**BLOCKED: do not install or update to npm `@cnkang/qdrant-memory-dsh-bundle@0.2.0-rc.6`.**
The registry archive lacks `native/index.js`. The entry point imports this module
before selecting a mode, so even the default Legacy mode fails to load.
Changing mirrors, reinstalling the same tarball or preparing a Launcher
cannot fix missing files. Use an exact Bundle version tested with your DSH host.

Keep working installations and their data in place. Do not downgrade, change
providers or migrate a profile to work around this packaging issue.

This document describes the unpublished `0.2.0-rc.11` candidate source, which
adds exact DSH `0.4.0-rc.1` compatibility while retaining `0.3.0-rc.3` and
`0.3.0-rc.4`. The current published release is `0.2.0-rc.10`, available on npm
(`latest` and `next` as of 2026-12-30) and as a
[GitHub prerelease](https://github.com/cnkang/qdrant-memory-mcp/releases/tag/dsh-bundle-v0.2.0-rc.10);
it supports DSH `0.3.0-rc.3` and `0.3.0-rc.4` only. Do not install rc.10 on
DSH 0.4 or bypass its requirements. The previous published `0.2.0-rc.8` remains
available with Launcher `0.1.0-rc.16` and Runtime `0.8.0`. The npm-only rc.9
release has no GitHub release and uses Launcher `0.1.0-rc.17`. The 0.4
qualification is for candidate source only; it does not broaden any published
overlay installer policy.
Back up the profile before upgrading DSH separately. Installing the Bundle
does not upgrade DSH. The Host supplies the official DSH MCP adapter (used only for stdio),
LLM message factory and SessionStore. The packed Bundle does not install
private copies of these Host services. Unified Owner uses the Runtime's verified-TLS
stdio-to-HTTPS bridge; an unavailable Owner fails the tool call rather than
blocking startup. See the [release assessment](https://github.com/cnkang/qdrant-memory-mcp/blob/main/docs/dsh-native/release-readiness.md).
Legacy MCP remains the default and pins Launcher `0.1.0-rc.18`, which
provisions the published Runtime `0.8.1`. Owner modes remain explicit opt-ins
and use the separately configured Owner; this update does not upgrade it. It contains
no memory engine, embeddings or Python code. The Python Runtime owns writes,
scope, ledger and recovery. The private `native/` directory is canonical source
included by the reviewed packer; it is not a second npm publication.

The Bundle declares one patch layer: a single `qdrant-memory` MCP server entry.
In Legacy and Unified Owner mode, DSH exposes four tools as `mcp__qdrant-memory__qdrant_memory_search`,
`..._add`, `..._update` and `..._delete`. Explicit operations only. The
default configuration never captures conversation turns automatically.

## Candidate storage modes

| `mode` | Explicit tools | Automatic memory | Storage |
| --- | --- | --- | --- |
| `legacy` (default) | Four existing MCP tools | Rejected if enabled | Existing prepared launcher profile |
| `native-owner` | None from this Bundle | Opt-in | Authenticated HTTPS Owner |
| `unified-owner` | Four MCP tools through the Runtime stdio bridge | Opt-in | The same HTTPS endpoint and token for both paths |

Select a mode in this Bundle's configuration before enabling
`auto_capture.enabled`, `auto_recall.enabled` and `memory_injection.enabled`.
Recall needs both the recall and injection switches. Legacy needs no Owner
token. Owner modes still require a compatible Runtime (`0.8.0` or `0.8.1` for
this release) in the absolute `QDRANT_MEMORY_RUNTIME_PYTHON` interpreter,
`QDRANT_MEMORY_DSH_OWNER_URL` with exact HTTPS `/mcp`, and a provisioned
`QDRANT_MEMORY_DSH_OWNER_TOKEN`. For a private CA, configure
`QDRANT_MEMORY_RUNTIME_CA_FILE` for both Runtime paths. Never put tokens in profile YAML.

One trusted identity owns one DSH profile. Do not share an Owner-enabled Host
among independently authorized users. Grants come from the Owner policy,
never model content or a supplied user/agent/scope field. Do not install this
Bundle alongside the old overlay or the private Native bundle.
Owner modes refuse activation while an existing `qdrant-memory` MCP route
still exposes tools, before opening another connection.

Changing mode does not migrate any data. Legacy and remote Owner data remain
separate until an operator explicitly previews, backs up, verifies and approves
a migration. No migration is performed by this package. Disable and stop the
old connection before changing storage targets. Incompatible embedding spaces
must be resolved through the Runtime's explicit migration workflow.

Capture writes a content-free activation watermark in the durable DSH Session.
First enable excludes earlier turns; disable/re-enable establishes a new
boundary. HMR retains the enabled boundary for receipt recovery. Backfill is
not provided. Recovery drains batches of eight with a sixteen-turn live queue;
it currently reads the full individual Session log once per recovery pass.

Only the staged build from `python scripts/pack_dsh_bundle.py --output-dir
dist/dsh-bundle` (repository root) includes the sibling Native module.
A direct directory pack is not a release artifact. See the
[release verification procedure](https://github.com/cnkang/qdrant-memory-mcp/blob/main/docs/publishing.md#adapter-attachments).
The candidate has not been published. See [rc.11 release readiness](../../../docs/dsh-native/release-readiness.md)
for the fixed-host test matrix, scope and remaining gates. Protected Cloud
and Desktop acceptance remain incomplete.

## Install

After checking the requirements below and approving the downloads, prepare the
backend and install the exact published Bundle:

```sh
npm install --global @cnkang/qdrant-memory-launcher@0.1.0-rc.18
qdrant-memory-launcher prepare dsh
dsh plugin --profile <name> add @cnkang/qdrant-memory-dsh-bundle@0.2.0-rc.10
```

## Requirements

- DeepSeek Harness host compatibility, enforced by the staged `engines.dsh`:
  - Published `0.2.0-rc.10` supports `0.3.0-rc.3` or `0.3.0-rc.4` only.
  - Unpublished candidate `0.2.0-rc.11` adds `0.4.0-rc.1` only (retaining
    `0.3.0-rc.3` and `0.3.0-rc.4`).
  DSH refuses to install a Bundle on other versions and
  skips it at startup if the host changes ("is incompatible with dsh").
  Other DSH prereleases are not supported. As of 2026-12-30, live npm
  `@deepseek-ai/dsh` `latest` and `next` are `0.4.0-rc.2`, and `alpha` is
  `0.4.1-alpha.1`; both are outside the declared ranges for `0.2.0-rc.10` and
  `0.2.0-rc.11` (as are earlier `0.3.0-rc.5` and `0.4.0-alpha.3`). DSH lets a
  user grant an exact-version exemption with `dsh plugin allow-version`; that is
  an explicit risk acceptance, not a supported configuration.
- Node.js `^24.22.3 || >=26.13.1`, as required by the supported DSH hosts.
- `pnpm` on `PATH` for `dsh plugin --profile <name> add`: the official DSH
  plugin manager forwards installation to pnpm.
- Network access for the first launcher download and for backend preparation
  (private Python, Runtime wheel and CPU model artifacts, about 250 MB).
- Free disk space for the managed root: programs, models and host profiles.

No system Python, uv/uvx, Ollama or Qdrant Server is required. The managed
root defaults to `qdrant-memory-managed` under the platform data directory
(`~/Library/Application Support` on macOS, `%LOCALAPPDATA%` on Windows,
`$XDG_DATA_HOME` or `~/.local/share` on Linux). Set an absolute
`QDRANT_MEMORY_MANAGED_ROOT` before starting DSH to use another location.

## Existing installations

The MCP probe must never run installation or downloads. A prepared backend
is separate from the DSH plugin. Keep its profile, locks and data intact.
Do not enable this Bundle and a Qdrant Memory overlay in the same profile.
One profile has one owner for embedded storage.

## Future upgrades

Upgrade only to a verified exact version. Never use an unpinned plugin update.
Disconnect the profile before an upgrade. FastEmbed 0.9.0-to-0.9.1 upgrades require an authorized export and
re-embedding into a new profile/collection; keep the previous launcher and data
until verification. See [pipeline upgrade guidance](https://github.com/cnkang/qdrant-memory-mcp/blob/main/integrations/managed/README.md#package-integrity).
For upgrades within the same pipeline, program versions install alongside
earlier versions. Profile, ledger and collection files remain in place. After
an upgrade, run `prepare dsh` again to refresh shared programs and the model
cache. A profile never migrates or resets itself. Incompatible data fails
closed.

## Uninstall

```sh
dsh plugin --profile <name> remove @cnkang/qdrant-memory-dsh-bundle
```

Removal edits the profile manifest. A running profile keeps its loaded
Bundle set: stop or restart the profile to close the active MCP connection
and release the storage writer lease. Removal does not delete the managed
root, the prepared profile or any memory. Never delete a `.provision.lock`
file or Runtime data locks while a process may still own them.

## Recovery

- A connection indicator or four discovered tools do not mean the backend is
  ready. If a call reports preparation pending or failed, no operation
  succeeded. Fix preparation before retrying.
- After an interrupted write, search for the affected memory and check its
  exact ID before repeating the operation. Never repeat an uncertain write
  unless a repeat is safe for that operation.
- A busy-profile error means another process owns the profile. Close that
  connection normally. Never remove locks to force a second writer.
- An interrupted installation can leave a provisioning lock. Confirm that
  the installer and its child processes have stopped, then inspect only that
  program's `.provision.lock`. Never reset a profile to bypass ownership.

## License

MIT. See `LICENSE`. Third-party attributes are listed in the shared launcher
package.
