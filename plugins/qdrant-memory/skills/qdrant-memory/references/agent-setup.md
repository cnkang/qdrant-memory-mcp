# Connect an agent

For shared mode, use [shared-memory setup](shared-memory.md) and [security boundaries](shared-security.md). Give each agent only its fixed-grant Owner token. Never add database write keys or mount Owner state into an agent.

Check the selected profile read-only first. Use [runtime setup](runtime.md)
for installation. Only run `init` on a separately authorized destination;
`doctor` can also open storage. Use absolute executable/profile paths.
Register only the selected MCP entry with the user's authorization.
Loading or installing the Skill does not authorize changing settings.

## Codex CLI

```bash
codex mcp add qdrant-memory -- /private/path/qdrant-env/bin/qdrant-memory \
  --home /private/path/profile mcp
codex mcp list
```

Check `codex mcp add --help` for the installed CLI's options.

## Claude Code

```bash
claude mcp add --transport stdio qdrant-memory -- \
  /private/path/qdrant-env/bin/qdrant-memory --home /private/path/profile mcp
```

Choose local/project/user configuration scope deliberately. See the
[official guide](https://code.claude.com/docs/en/mcp).

## OpenCode

Use the installed CLI to register the local server:

```bash
opencode mcp add qdrant-memory -- /private/path/qdrant-env/bin/qdrant-memory \
  --home /private/path/profile mcp
opencode mcp list
```

For manual config, V1 puts entries directly under `mcp` with `enabled`. V2 uses
`mcp.servers` and optional `disabled`. Consult the matching
[V1 guide](https://opencode.ai/docs/mcp-servers/) or
[V2 guide](https://dev.opencode.ai/v2/docs/mcp-servers/) before editing.

## Pi

```bash
pi mcp add qdrant-memory -- /private/path/qdrant-env/bin/qdrant-memory \
  --home /private/path/profile mcp
pi mcp list
```

Older Pi versions may need upgrading. See [Pi MCP documentation](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/mcp.md).
Load the skill with `/skill:qdrant-memory` after installation/discovery.

## Other agents and Hermes

Compatible stdio MCP clients can discover four `qdrant_memory_*` tools. Hosts
may prefix their names. Agents with command execution can use the JSON CLI through
[usage](usage.md). Interface compatibility is not a claim that every host/model
has been tested.

Hermes users can keep native tools and `hermes qdrant-memory` without switching
profiles. Its CLI provides maintenance/migration. Standalone adds scoped CRUD.
Avoid concurrent embedded writers against the same storage.

Use one memory interface per Hermes profile, preferably the native plugin.
Check `hermes plugins list` and follow [Hermes interface choice](../SKILL.md#hermes-interface-choice).
Installation alone does not authorize provider switching. Keep the current
provider and data in place. Register MCP instead only when the user chooses
that interface, never alongside the native provider for the same profile.
