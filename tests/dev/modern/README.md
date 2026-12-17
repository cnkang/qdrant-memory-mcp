# Isolated stdio acceptance fixture

Development-only dependency overlay for SDK 2.x and HTTPX2. CI installs the
hash-verified public Runtime wheel at an explicit path, builds the metadata-only
MCP distribution and tests both minimum and latest compatible dependency pairs.
See the [published-path instructions](../../../docs/releases/0.4.0.md#optional-isolated-stdio).
