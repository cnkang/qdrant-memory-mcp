# Version compatibility and maintainer upgrade checklist

## Current published versions (2026-12-27)

| Component | Published version | Availability |
|---|---|---|
| Codex plugin | 0.1.5 | `cnkang` Marketplace at `118543bdb760d88ca0cf687c85bac032f29f68a3`; not submitted to the OpenAI public directory |
| MCP distribution | 0.4.0 | GitHub, PyPI and MCP Registry |
| Runtime | 0.8.0 for MCP and Codex; latest 0.8.1 | Public PyPI releases |
| Skill | 0.4.10 in Codex and WorkBuddy 0.2.7; latest 0.4.11 | Latest standalone snapshot `skills-20261220.1` |
| Managed Launcher | 0.1.0-rc.18 | Public npm prerelease with Runtime 0.8.1. The Codex plugin uses its own Node launcher |

## Managed Launcher versions and installation

The [published Launcher README](../integrations/managed/README.md) in this
checkout is part of the immutable Launcher `0.1.0-rc.16` package and describes
that release. Its candidate wording reflects the time that package was prepared.
Use the versions below for a new installation.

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

### Install and prepare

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

Preparation, first connection, storage and upgrade procedures are described in
the [Launcher README](../integrations/managed/README.md). Runtime 0.8.0 and 0.8.1
both allow 15 minutes per model file and 30 minutes for all network downloads
during explicit preparation.

The `runtime.json`, `requirements.lock` and `bootstrap.mjs` files in this
checkout describe Launcher `0.1.0-rc.16`. Published Launcher `0.1.0-rc.18`
retains FastEmbed 0.9.1 and Pillow 13.0.0 and updates grpcio to 1.86.1.

## Historical version map (2026-11-06)

Inventory recorded 2026-11-06 after Skills PRs #56 and #57 and MCP PR #79 were rebase-merged.
No host adapter release was synchronized by that task.

| Component | Current candidate pin | Evidence / compatibility boundary |
|---|---|---|
| Plugin | 0.1.3 candidate | Independent plugin version, bumped for the bundled Skill 0.4.1 update. Current GitHub Marketplace package is a lightweight source install. |
| MCP distribution | 0.3.1, tag commit `e106f7de29da1a4ef889ccd589bdc76bb5092d6a` | Metadata/stdio adapter; delegates all memory operations to the Runtime. |
| Runtime | 0.6.0, release commit `dee6777432f17523db75f6be32cf3ef15e48235c` | Authoritative Qdrant, embedding, scope, SQLite ledger, recovery and WriterLease implementation. |
| Skill | 0.4.1 candidate, merged Skills commit `8f6e5280559f7f1d5e04781c6910b8c33b5f2dae` | Guided operator workflows from PR #54, clarifications from PR #56, the handoff export path fix from PR #57, and Codex profile/model identity clarifications from PR #58; the plugin snapshot matches all 21 source files. |
| Launcher | Plugin 0.1.3 source | Dependency-free Node ESM host adapter. The Desktop-only ZIP still requires a bundled or confirmed host Node runtime. |
| Python test matrix | 3.11 / 3.14 | Runtime PR #127 merged at `b05143da0311d956d8479024d2aeff8253dfb907`; exact-SHA run [42159067998](https://github.com/cnkang/hermes-plugin-qdrant-memory/actions/runs/42159067998) passed Python 3.11/3.14 behavior and host-compatibility jobs, MCP protocol coverage, SonarCloud and the required security gate. Issue #118 remains open in GitHub as a tracking record. |
| Model | FastEmbed 0.9.1; MiniLM-L12-v2, 384 dimensions | 252,138,706 bytes of immutable verified model files. Model cache is separate from plugin code. |

The Skill source change is limited to onboarding instructions; Runtime, tool
schemas and data formats are unchanged. The new operator guide keeps setup,
diagnostics, migration and export in the separately installed Runtime CLI.

## Host boundaries

- Hermes Native Provider, WorkBuddy Connector and DSH Bundle continue using
  their existing Runtime integration contracts.
- OpenCode/Pi use the existing MCP distribution and tool schemas.
- Codex Marketplace remains the source-install target.
- Desktop-only is a separate future archive target; it must reuse the same
  Runtime, schemas, Skills and Profile format.
- Do not alter Qdrant schema, Profile, Ledger or collection identities merely
  to make packaging easier.

## Maintainer upgrade checklist

1. Reconfirm Runtime, MCP and Skill tags/commits from their authoritative
   repositories. Verify pinned Skill bytes against the package snapshot.
2. Inspect the exact Runtime and MCP diff, run their migration, MCP protocol,
   crash/recovery, embedding fingerprint and host compatibility suites.
3. Run every Python matrix cell with the declared interpreter and record
   `sys.executable`, `sys.version`, implementation, `pip`/`uv`, installed
   Runtime distribution and install path. Bind evidence to the exact commit.
4. Resolve Runtime #115 through worker/ledger/lease evidence. Do not increase
   timeouts or add retry loops as a substitute for a root cause.
5. Build the Marketplace source archive with
   `python scripts/build_codex_plugin.py --output <path>` and run
   `--validate`. This target does not produce a Desktop-only package.
6. Build a Desktop candidate only from a clean commit and complete per-platform
   bundles. Verify provenance, wheel hashes, executables, SBOM, licenses,
   archive paths, secret scan, ZIP SHA-256 and exact contents.
7. Install that exact archive on each confirmed Desktop platform. Test CPU
   preparation, four tools, migration, persistence, update, rollback and
   uninstall. Record unexecuted cells as NOT VERIFIED.
8. Confirm Plugin Creator normalization using a supported validation path.
   Preserve portable root manifest authority and verify the environment overlay
   does not widen scope or expose values.
9. Update `release.json`, test matrix, listing drafts and demo evidence. Keep
   the source Marketplace and Desktop-only candidate versions independently
   traceable.
10. Prepare a reviewable PR and internal artifact. Do not merge, tag, publish or
    submit unless separately authorized.

## Forward migration and rollback

Before capturing an embedding-migration snapshot, pause and drain every writer
targeting the source collection on every host. Runtime's `WriterLease` is a
local OS file lock and does not coordinate writers on other hosts. Keep all
writers paused through snapshot capture, re-embedding, record-count and
representative-search verification, and the user-approved switch to the new
collection. Resume writers only after cutover completes, targeting the selected
collection.

Keep the old plugin version and Runtime environment available. Before any
Runtime or embedding-pipeline upgrade, make and verify coordinated backups of
the user Profile and its Qdrant collection using their supported backup
procedures. The JSON/Markdown handoff export is not a backup of either and
cannot restore the Profile or collection. If an embedding fingerprint changes,
create a new collection, reembed, verify record counts and representative
searches, then switch only after user approval. Keep the old collection/cache
for rollback. Before recording the post-switch change list for a rollback, pause
every writer against both collections. Keep writers paused through
reconciliation and until the switch back is complete.
Warn the user that every memory change made after the switch — additions,
updates and deletions against the new collection — would be lost or reverted
by reactivating the old collection. Record and review those post-switch
changes while writers are paused, present a verified reconciliation plan that
reapplies every addition,
update and deletion to the rolled-back collection, and switch back only after
the user approves that plan. An equivalent atomic cutover may replace the
pause only if it prevents writes from being omitted from the approved
reconciliation plan or hidden by rollback. Never overwrite a user's
existing Collection or mutate native Codex storage.
