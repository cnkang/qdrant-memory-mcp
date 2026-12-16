# DeepSeek Harness

**Do not install, update to, or enable the published npm Bundle
`@cnkang/qdrant-memory-dsh-bundle@0.2.0-rc.6`.** On 2026-12-13, both
`latest` and `next` pointed to this version. Its entry point imports
`#qdrant-native` before mode selection. The manifest maps that import to
`./native/index.js`, which the published tarball omits. Even `legacy` fails
to load. A local checkout or successful launcher preparation does not verify
the npm artifact. Do not downgrade or change an existing profile as a workaround.

**DSH Bundle rc.7 candidate target: DSH `0.3.0-rc.3` only.** This does
not make a published npm Bundle installable. New versions require passing real
host contract tests in the MCP repository. DSH 0.2.x and earlier 0.3.0
prereleases, including `0.3.0-rc.2`, are not supported by the rc.7 candidate.
Check `dsh --version` and confirm the current installation guide agrees before
any setup. On another version, do not set up or enable Qdrant Memory and do not
work around the check: DSH rejects the staged Bundle ("is incompatible with
dsh"), and the overlay setup stops with "DSH was not launched". An
exact-version exemption (`dsh plugin allow-version`) is a user's explicit risk
acceptance, not a supported setup.

For a separately authorized explicit MCP setup in a dedicated profile, use
the **Python/uvx overlay** with DSH's official `@deepseek-ai/dsh-mcp-client`.
Follow only the overlay section of the [English installation guide](https://github.com/cnkang/qdrant-memory-mcp/blob/main/docs/dsh-integration.md#alternative-pythonuvx-overlay)
or [中文说明](https://github.com/cnkang/qdrant-memory-mcp/blob/main/docs/dsh-integration.zh-CN.md#备选pythonuvx-overlay).
For DSH `0.3.0-rc.3`, use this route only once the current installation guide
explicitly supports that exact version. The overlay does not load the Bundle,
capture turns or prefetch memory.
Loading this Skill does not authorize installing software or modifying a profile.

## Native lifecycle adapter status (source preview only)

The source candidate pins exactly DSH `0.3.0-rc.3` and its Node.js floor; read
the current pins from the [MCP guide](https://github.com/cnkang/qdrant-memory-mcp/blob/main/docs/dsh-integration.md#native-lifecycle-adapter-unreleased-preview)
instead of assuming a version. A passing source check does not make any npm
Bundle installable.
The published launcher pin is `0.1.0-rc.15` and selects Runtime 0.7.3.
The private Native module is not a separate publication.
Runtime 0.6.2 added recovery for persisted Owner events.
When `auto_capture.enabled` is true, DSH session recovery checks
eligible receipts and automatically sends `remote-event --action retry` for
`ACCEPTED`, `PENDING`, and `FAILED` events, reusing each stable event ID. This
does not ask for separate per-event confirmation; the Owner still checks the
configured token, scope, and idempotent receipt. Enable automatic capture only
when unattended retries are authorized for that profile. Disable it to stop
background capture and recovery. The protected Cloud matrix with real-model
Ollama calls is not yet green, full UPDATE/CONFLICT and cross-client
acceptance is incomplete, and Desktop GUI acceptance remains unverified.

The candidate defaults to `mode: legacy`, preserving the existing four tools
without requiring an Owner token. It rejects automatic memory in Legacy mode.
`native-owner` selects only the HTTPS Owner lifecycle; `unified-owner` connects
the four tools and lifecycle to the same endpoint and token. Changing modes
never migrates existing profile data. Do not combine the Bundle with the old
overlay or the private Native package.

One Owner-enabled DSH profile represents one trusted identity; a shared Host
does not authorize every person using it. First enabling Capture excludes
earlier history. Recovery may replay only turns after the durable activation
boundary, using stable Owner receipts; no implicit backfill is authorized.

The preview keeps `auto_recall.enabled`, `auto_capture.enabled`, and
`memory_injection.enabled` false by default. Recall needs both recall and
injection enabled; capture is independent. It asks DSH's current model route to
extract candidates and sends those candidates, not the raw assistant transcript,
to the authenticated Python Owner. DSH's configured model still receives the
turn content for extraction. Use a distinct Owner token for each unrelated DSH
profile. On a shared Owner, bind each unrelated profile to a distinct logical
agent and private space.
Runtime remains responsible for scope, relation review, deduplication,
durable receipts and Qdrant writes. No automatic sharing between DSH, Hermes,
or WorkBuddy private profiles is implied.

For the Bundle's storage modes, mode changes, uninstall and recovery, read the
[candidate Bundle configuration guide](https://github.com/cnkang/qdrant-memory-mcp/blob/main/integrations/dsh/bundle/README.md).
For the Native adapter's configuration recipes and its separate rollback
(disable the switches, then remove only the Native plugin), read the
[Native adapter guide](https://github.com/cnkang/qdrant-memory-mcp/blob/main/integrations/dsh/native/README.md#migration-rollback-and-troubleshooting).
For the support policy and validation evidence, read the
[DSH validation report](https://github.com/cnkang/qdrant-memory-mcp/blob/main/docs/dsh-validation.md#dsh-support-policy-2026-12-15).
The synthetic tests and profile install smoke do not establish real-model,
AgentLoop, Qdrant/CPU embedding, or desktop GUI acceptance.

## Explicit MCP setup

Install this canonical `qdrant-memory` directory under a standard DSH Skill
root, such as `.agents/skills` in the selected project. DSH discovers
`qdrant-memory/SKILL.md` under that root. Keep its `references` and `scripts`
together. DSH's filesystem provider also
supports custom Skill roots. Point it at the directory that contains
`qdrant-memory`, not at `SKILL.md`. Do not maintain an independently edited copy.

Choose a DSH memory profile. A dedicated profile is recommended. Authorized
agents can also share one profile when they connect one at a time, under the
[shared memory](shared-memory.md) rules. Prepare the backend before you enable
the MCP overlay. DSH can start and close a temporary probe process before it
starts the persistent connection. Never put downloads or initialization in that
probe.
Apply the additional overlay with `dsh web --patch /absolute/path/to/overlay`.
Do not overwrite `cordis.patch.yml` or modify the default Profile. Enable only
one Qdrant Memory overlay per profile. Never combine it with a Bundle.

The four-tool checks below apply to the overlay. In the source preview
they also apply to `legacy` and `unified-owner`. The `native-owner` preview
opens no MCP connection and provides no MCP tools.

With server name `qdrant-memory`, discover:

| Tool | Operation |
| --- | --- |
| `mcp__qdrant-memory__qdrant_memory_search` | Scoped recall |
| `mcp__qdrant-memory__qdrant_memory_add` | Authorized explicit save |
| `mcp__qdrant-memory__qdrant_memory_update` | Authorized exact-ID replacement |
| `mcp__qdrant-memory__qdrant_memory_delete` | Authorized exact-ID deletion |

DSH scrubs credential-shaped variables from inherited stdio environments.
Explicitly forward required credential variables in the trusted MCP configuration
with `!!js process.env.VARIABLE`. Do not put secret values in YAML, arguments,
Skill text, transcripts or diagnostics. Respect DSH tool approval and cancellation.

For explicit MCP, a connected transport and four discovered
tools do not establish backend readiness. If preparation is pending or fails,
report that no operation succeeded. These MCP checks do not apply to
`native-owner`, which has no MCP transport or tools.
After an interruption, the outcome of a write can stay unknown. Do not repeat
an uncertain write unless a repeat is safe for that operation. To check the
result, compare the exact operation and its ID, not search ranking. For
acceptance, save a synthetic fact in one session. Retrieve and use it in a
fresh session without the old transcript. Then verify exact-ID update/delete
and full host restart persistence. Distinguish official client tests from
model/GUI acceptance. Neither implies automatic extraction or prefetch.

Use [maintenance](maintenance.md) through the standalone CLI when authorized.
Do not require Hermes CLI or WorkBuddy metadata. Never bypass WriterLease or open
the same embedded storage from two hosts. See [shared memory](shared-memory.md).
