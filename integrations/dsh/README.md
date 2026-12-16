# DeepSeek Harness integration

See the [English guide](../../docs/dsh-integration.md) or
[中文指南](../../docs/dsh-integration.zh-CN.md).

- `bundle/`: **BLOCKED**. Do not install or update to
  `@cnkang/qdrant-memory-dsh-bundle@0.2.0-rc.6`: npm lacks `native/index.js`
  even for Legacy mode. The reviewed source is a unified Host Bundle
  for the official `dsh.bundle.patch` contract. It connects the public managed
  launcher by default and can explicitly select one HTTPS Owner for tools and
  opt-in Native lifecycle. Backend preparation is a separate explicit step.
- `qdrant-memory.cordis.yml`: compatibility URL for the published 0.3.5 guide.
- `qdrant-memory-mcp-0.3.6.cordis.yml`: Python/uvx overlay for the prepared
  0.3.6 release. Confirm the package is available on PyPI and prepare a separate
  profile before using `--patch`.
- `qdrant-memory-mcp-0.3.7.cordis.yml`: published overlay pinned to public
  Runtime 0.7.3 for MCP 0.3.7.
- `native/`: unpublished, opt-in Cordis lifecycle adapter for the exact
  `@deepseek-ai/dsh@0.3.0-rc.3` lane; no other DSH version is supported. It requires the companion Runtime
  candidate-event support and keeps automatic recall, capture, and memory
  injection disabled by default. See [native setup](native/README.md),
  [中文设置](native/README.zh-CN.md), and the
  [validation report](../../docs/dsh-native/validation.md).
- `package.json` / `package-lock.json`: exact official DSH packages for
  the official `0.3.0-rc.3` integration tests, not a second server.

Use one published MCP route per profile. Never enable the Bundle and the
overlay together. Defer Native upgrades until a replacement is verified. Keep the
private Native source package unpublished. See [release evidence and remaining
gates](../../docs/dsh-native/release-readiness.md).
