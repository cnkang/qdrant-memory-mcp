# WorkBuddy installation

The published connector uses the managed launcher and WorkBuddy's managed
Node.js runtime. It removes the need to install Python/uvx or Ollama manually.
The connector ZIP ships one `mcp.json` that pins the exact public launcher
version. `mcp.uvx.json` documents the older Python/uvx custom-MCP route for
advanced users and is not part of the ZIP.

## How the managed connector works

[WorkBuddy's connector specification](https://open.workbuddy.cn/en/docs/connector)
requires at least 5.0.0 for managed Node.js and npm registry fields on stdio
servers. This is a schema minimum, not a GUI acceptance result. The
[published 0.2.7 ZIP](https://github.com/cnkang/qdrant-memory-mcp/releases/tag/workbuddy-v0.2.7)
declares:

```json
"command": "npx",
"args": ["-y", "@cnkang/qdrant-memory-launcher@0.1.0-rc.16", "mcp", "workbuddy", "--auto-setup"],
"runtime": {"type": "node", "version": "20"},
"npmRegistries": ["https://registry.npmjs.org"]
```

That ZIP uses Runtime 0.8.0 and Skill 0.4.10. The unpublished 0.2.8 [source draft](../integrations/workbuddy/mcp.json)
uses launcher `0.1.0-rc.18`, Runtime 0.8.1 and Skill 0.4.11. The earlier published
0.2.6 ZIP uses launcher `0.1.0-rc.10`, Runtime 0.6.2 and Skill 0.4.4. Check the ZIP's
`provenance.json` and `mcp.json` together; the connector version alone does
not identify the tested bytes.

The Node front end promptly completes MCP initialization and exposes the four
fixed memory schemas. It then prepares dependencies in the background. Until
the Python backend is ready, tools return an explicit error. No memory write
is queued or reported successful. Dependencies, bootstrap and model files are
pinned and verified. Setup uses only the Runtime's supported CLI.

The connector accepts only the canonical npm registry. Package validation rejects
mirror or additional registry entries. Public release validation compares the
exact launcher's identity and integrity against the checked-in pin. At runtime,
npx still trusts canonical registry integrity metadata. This is not an independent
repository-digest check before every execution. Deployments requiring that extra
boundary should preinstall and verify the approved launcher through their host's
artifact policy. This change does not republish existing connector assets.
The managed connector now allows 60 seconds for the cold `npx` launch and MCP
handshake. Earlier acceptance measurements were within the former 30-second
budget; the larger limit leaves more room for a slow first npm download. The
[historical probes](workbuddy-one-click-validation.md#historical-evidence)
recorded cold handshakes of 15.5 and 21.5 seconds on Windows. They do not
certify the current launcher.

The same program installer serves DSH, but DSH preparation is explicit and
separate from its temporary MCP probe. Shared installation does not mean shared
data: each host has its own profile and agent identity. Hermes is unchanged.
See [cross-harness architecture](cross-harness-architecture.md).

## Credentials and lifecycle

The local CPU preset needs no service account or API key. Download/install
processes receive no service credentials. Optional Cloud configuration remains
on the existing Python path. The managed connector does not provide a Cloud
credential-form preset or certify multi-writer sharing.

Disconnect closes Python stdin, then escalates termination if necessary. A
backend crash closes the bridge so WorkBuddy can reconnect. No write is
automatically replayed. Installation failures are explicit and retryable. A
force-killed installer may require operator inspection of its installation lock.
Never remove Runtime data locks or reset a profile to bypass ownership.

Program/dependency changes install alongside earlier versions. Profile, ledger
and collection files remain in place. Incompatible data must fail closed.

## Release boundary

The published 0.2.7 connector uses a published Runtime wheel and pins Skill 0.4.10
at [merged commit `85f50ff`](https://github.com/cnkang/skills/commit/85f50ff8a880538031f27cab42c9976f571f9b2b).
That commit is distinct from the
[published Skill 0.4.10 snapshot](https://github.com/cnkang/skills/releases/tag/skills-20261219.1).
The 0.2.8 draft selects Skill 0.4.11 from
[`skills-20261220.1`](https://github.com/cnkang/skills/releases/tag/skills-20261220.1).
Check the exact commit, not just the version. The release workflow checks
the launcher's public registry integrity and the exact Skill checkout. It
does not verify that the Skill commit has its own published snapshot.

Marketplace ZIP import and managed-Node
GUI acceptance remain maintainer gates before marketplace submission. The
repository records only measured, reproducible acceptance. Do not advertise
marketplace one-click support before those gates pass. Do not replace published
tags.
