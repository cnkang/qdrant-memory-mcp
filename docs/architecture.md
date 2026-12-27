# Distribution boundary

`pyproject.toml` declares no packages or Python modules. Its console script
references `qdrant_memory.standalone:main`, supplied by the exact upstream
dependency `hermes-plugin-qdrant-memory[mcp]==0.8.0`. A wheel contains only
dist-info metadata and the license. There is no shim or business implementation.

Runtime source: https://github.com/cnkang/hermes-plugin-qdrant-memory

Skill source: https://github.com/cnkang/skills/tree/main/qdrant-memory

Versions are independent: the published 0.4.0 MCP distribution pins public Runtime 0.8.0.
The managed launcher and existing adapters retain their own published pins.
The latest published Runtime is 0.8.1, installed by Launcher `0.1.0-rc.18`.
See the [version matrix](cross-harness-architecture.md#versions-and-availability).
`runtime-source.json` records the immutable Runtime commit and PyPI hashes.
Release acceptance uses the public wheel, never a source-built replacement.

Only the [opt-in isolated stdio launcher](releases/0.4.0.md#optional-isolated-stdio)
selects HTTPX2 for its embedding requests. Both SDK majors remain supported by
the unchanged default installer. Hermes keeps its own dependency environment.

The only Python files in this repository are release/verification scripts and
tests. They never implement Qdrant, embedding, ledger or MCP server behavior.
The fixture responds to embedding HTTP requests exclusively in tests. Its
temporary profiles never reference personal data or production services.
