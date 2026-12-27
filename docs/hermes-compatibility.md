# Hermes compatibility

Hermes users should start with the official
[Hermes Plugin Catalog](https://github.com/NousResearch/hermes-agent/blob/main/plugin-catalog/qdrant-memory.yaml):

```sh
hermes plugins install qdrant-memory
hermes plugins enable qdrant-memory
hermes memory setup
```

As of 2026-12-27, the live Catalog and the catalog bundled with Hermes 1.1.1
install Qdrant Memory 0.8.1 from commit
[`7d015a3892fa865d9c0e22700c8576e9575681c3`](https://github.com/cnkang/hermes-plugin-qdrant-memory/commit/7d015a3892fa865d9c0e22700c8576e9575681c3).
This native plugin requires Hermes 1.0.1 or later. Hermes 1.0.1 bundles an older
fallback catalog that selects 0.7.3 at
[`62cf418f3de3ab59dd93989eb5f5c40131317605`](https://github.com/cnkang/hermes-plugin-qdrant-memory/commit/62cf418f3de3ab59dd93989eb5f5c40131317605).
Check the installed plugin version after installation. The standalone MCP
distribution does not require Hermes.

Existing Hermes users can keep using the native Qdrant Memory plugin and their
current profile, model and configuration. The new WorkBuddy/DSH adapters are
opt-in. They do not register a second Hermes memory provider, import its
profile, change its embedding defaults or call its lifecycle callbacks.

The shared Runtime remains in
[`hermes-plugin-qdrant-memory`](https://github.com/cnkang/hermes-plugin-qdrant-memory).
This repository adds process/configuration adapters only. The published MCP
dependency remains unchanged. The managed CPU setup uses the published
launcher and the released Runtime wheel, separately from existing Python
environments.

Hermes still owns automatic turn extraction and prefetch. The four MCP tools
provide explicit operations. Do not enable both the native plugin and a second
MCP connection against the same embedded profile. By default, do not register
Qdrant MCP at all in a Hermes profile that uses the native plugin. Close its current owner before
maintenance or migration. Do not bypass WriterLease.

Changes to shared Runtime behavior require its full Hermes regression gate.
That gate covers native provider/lifecycle, inherited/default models,
Ollama/cloud embedding, fingerprint compatibility, scope, WriterLease,
ledger/recovery, MCP and restart persistence. External services and actual models have separate acceptance gates.
Skipped checks are unverified capabilities. Adapter tests do not replace those gates.
See [validation](dsh-validation.md) for this change's evidence and limits.
