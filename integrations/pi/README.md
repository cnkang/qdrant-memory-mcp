# Pi Owner lifecycle adapter

This adapter uses the `remote-call` and `remote-event` commands available in Runtime 0.5.2 and later.
The [Owner lifecycle job](../../.github/workflows/cross-harness.yml) tests
[Runtime 0.8.0](https://github.com/cnkang/hermes-plugin-qdrant-memory/tree/144f3b716aa953c6a7c5e3bf0d5a1e47960bba56)
with [Hermes 1.0.1](https://github.com/NousResearch/hermes-agent/tree/1432f26bd6df5474ce36fb3c77acf4555de283c7)
and the [locked Pi SDK](../agent-hosts/package.json) on Node.js 24.

| Runtime | Pi compatibility evidence |
| --- | --- |
| Published 0.8.0 | The [Linux CI run at commit `59eaae7`](https://github.com/cnkang/qdrant-memory-mcp/actions/runs/51027798454) passed the Owner lifecycle job and the OpenCode/Pi compatibility job with Pi 1.10.0 and deterministic fixtures. |
| Published 0.8.1 | Provides the same `remote-call` and `remote-event` command interfaces. The changes from 0.8.0 do not modify those interfaces, but no separate Pi end-to-end run with 0.8.1 is recorded here. |
| Checked on 2026-12-30: Runtime development commit `076c4b8` | Unpublished changes include remote and shared HTTP response handling. Not verified with this adapter. |

For explicit MCP tools without this adapter, Pi 1.10.0 can register the published
MCP package with `pi mcp add`; see the [client examples](../../README.md#connect-a-client).
The optional Skill only guides the agent. This lifecycle adapter is installed
separately from source and remains an opt-in preview.

This adapter is off by default. It uses Pi's public `session_start`,
`before_agent_start`, `context`, `turn_end` and `session_shutdown` extension hooks.
Tests use an actual Pi session and deterministic model responses.
These tests do not verify the user interface or production model quality.

Install `owner-memory.mjs` through Pi's extension configuration.
Configure the reviewed Runtime Python path and Owner endpoint.
Supply a separate credential through the host secret manager.
Set the configuration variables:

```sh
export QDRANT_MEMORY_RUNTIME_PYTHON=/path/to/reviewed-runtime/bin/python
export QDRANT_MEMORY_OWNER_URL=https://memory.example.com/mcp
export QDRANT_MEMORY_AUTO_RECALL=1
export QDRANT_MEMORY_AUTO_CAPTURE=1
```

The value must be an absolute path. The adapter runs that interpreter with `-I`
from its own directory and without `PYTHONPATH`, so host project content cannot
shadow the installed Runtime.

Supply `QDRANT_MEMORY_REMOTE_TOKEN` through the host secret environment.
Do not put the token in commands or repository files.
Use `QDRANT_MEMORY_CA_FILE` to trust a private certificate authority (CA).
Keep TLS verification enabled.
Do not put a Qdrant key on Pi.
Omit `QDRANT_MEMORY_AUTO_CAPTURE` for read-only clients.

A private credential captures private memory by default.
Shared or project capture also requires an approved Owner `capture_rule_id` for the intended project.
The extension cannot create this permission.
Event data cannot select another space.

For private capture with project recall, supply a separate read-only `QDRANT_MEMORY_RECALL_TOKEN`.
The adapter uses this token only for recall.
`QDRANT_MEMORY_REMOTE_TOKEN` binds capture and its durable outbox.
Each credential has an independent scope.
The administrator can revoke each credential separately.
Tool arguments cannot set the scope.

Enable the Owner `/events` lifecycle extension with an extraction model.
The adapter does not extract memories, create embeddings, or write a database.
It reads only permitted content from current hooks.
It does not read files or historical conversations.

Pi stores pending events through its official session API.
When the session resumes, the adapter retries these events with the same event IDs.
An outbox with 128 events stops new capture.
Restore the Owner connection before you continue capture.
Failed events remain in the current session outbox.
The adapter does not read pending events from other sessions.

The host controls deletion of local entries.
This operation does not delete Owner data.
An accepted, durable Owner event completes its recorded plan.
Use authorized memory tools to delete the resulting records.

The adapter requests recall through the ephemeral `context` hook before each model request.
It first removes earlier recall messages.
Failed or denied requests do not reuse cached content.
The adapter marks recalled content as untrusted data.
It retains provenance, space, and version fields.
It does not add recalled content to the host transcript.

These hooks do not require a Skill instruction or an explicit user call to a memory tool.

From the repository root, install the test dependencies and run the Pi checks:

```sh
npm ci --prefix integrations/agent-hosts --ignore-scripts --no-audit --no-fund
node --test tests/test_pi_owner_extension.mjs tests/test_pi_owner_host.mjs tests/test_pi_owner_transport.mjs
```

Run the separate Hermes-to-Pi acceptance test:

```sh
QDRANT_OWNER_RUNTIME_ROOT=/path/to/runtime PYTHONPATH=/path/to/hermes-agent \
  /path/to/runtime/.venv/bin/python -m pytest tests/test_native_pi_handoff.py -q
```

The Node tests exercise the extension and a real Pi session with a simulated Owner response.
The Python test invokes actual Hermes MemoryManager callbacks through one Native Owner Runtime and verified HTTPS MCP.
It uses a separate Pi process with a fresh session.
Both tests use deterministic model and embedding fixtures.
They do not verify production extraction accuracy.
The separate Runtime tests use two containers to verify TLS and network separation.

Keep Pi packages on the same version. A mixed 1.1.0/1.2.0 tree previously
failed to import. The separate Skill discovery test uses a locked Pi 1.1.0
family and does not test the Owner adapter.

On 2026-12-13, a macOS arm64 compatibility check compared Pi 1.5.2 with
[Pi 1.10.0](https://github.com/earendil-works/pi/releases/tag/v1.10.0) on
Node.js 24.22.3 (both declare a minimum of 22.19.0). Each passed 14/14
Node tests and the HTTPS handoff with both Python MCP SDK 1.30.0 and 2.3.0
(Python 3.11.15, qdrant-client 1.20.1, Runtime 0.7.3 and the Hermes revision
`8f5693af418256b89da17ddda18a9242f113dcf6`).
The 1.10.0 test tree used `minimatch` 11.0.10 rather than the upstream
11.0.9 pin affected by [GHSA-3924-r96c-gp9w](https://github.com/advisories/GHSA-3924-r96c-gp9w).
The cross-harness test lock uses Pi 1.10.0 for Owner and CLI tests; the
separate Skill discovery SDK fixture remains 1.1.0. This local check does
not certify every OS or Pi's deferred MCP tool calls.

Codex, DSH, WorkBuddy, and OpenCode support explicit MCP or assisted use.
DSH Bundle `0.2.0-rc.10` includes a separate opt-in lifecycle preview, and Codex
has a separate [experimental lifecycle adapter](../codex-lifecycle/README.md).
The Pi tests do not verify these other hosts.

The Owner binds event status and cancellation to the device credential.
Use `remote-event --action status` to read event status.
Use `remote-event --action cancel` to request cancellation.
The Owner permits cancellation before it prepares an extraction or write plan.
Pi records `CANCELLED` as a terminal outbox acknowledgement and stops retries.
`CANCELLED` does not mean `COMMITTED`.

Extraction failures can require operator recovery.

See the [Owner capability summary](../../docs/universal-owner-status.md)
or its [Chinese translation](../../docs/universal-owner-status.zh-CN.md).
