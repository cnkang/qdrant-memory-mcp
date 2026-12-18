/**
 * Exact public npm launcher acceptance.
 *
 * Runs the reviewed connector command and the reviewed DSH command through
 * `npx` with the exact pinned public package. No source checkout, no local
 * build, no system Python. Two modes:
 *
 *   node tests/public-launcher-acceptance.mjs --handshake-only
 *     Cold npx download, MCP initialize and tool discovery must finish
 *     within the connector timeout. Preparation starts in the background and
 *     is aborted by close; the probe must stay clean.
 *
 *   node tests/public-launcher-acceptance.mjs
 *     Full cold flow: preparation runs, CRUD and fresh-process persistence
 *     pass for both host profiles. The workbuddy phase resumes preparation
 *     that an aborted probe interrupted.
 *
 * --workbuddy-connector selects the version from the reviewed connector JSON.
 *
 * The managed root must not traverse symlinks (the launcher rejects those),
 * so on macOS do not place it under /tmp or /var.
 */
import { readFile } from 'node:fs/promises';
import { runLauncherAcceptance } from './launcher-acceptance.mjs';

const launcher = JSON.parse(await readFile(new URL('../launcher-source.json', import.meta.url), 'utf8'));
const workbuddyConnector = process.argv.includes('--workbuddy-connector');
const connector = workbuddyConnector
  ? JSON.parse(await readFile(new URL('../integrations/workbuddy/mcp.json', import.meta.url), 'utf8'))
  : null;
await runLauncherAcceptance({
  reportPath: process.env.QDRANT_PUBLIC_ACCEPTANCE_REPORT,
  spec: connector?.mcpServers['qdrant-memory'].args[1] ?? `${launcher.name}@${launcher.version}`,
  handshakeOnly: process.argv.includes('--handshake-only'),
});
