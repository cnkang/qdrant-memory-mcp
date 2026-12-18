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
 * --workbuddy-connector changes only the WorkBuddy pin, leaving DSH on its reviewed legacy pin.
 *
 * The managed root must not traverse symlinks (the launcher rejects those),
 * so on macOS do not place it under /tmp or /var.
 */
import { readFile } from 'node:fs/promises';
import { runLauncherAcceptance } from './launcher-acceptance.mjs';
import { publicLauncherSpecs } from './public-launcher-env.mjs';

const launcher = JSON.parse(await readFile(new URL('../launcher-source.json', import.meta.url), 'utf8'));
const workbuddyConnector = process.argv.includes('--workbuddy-connector');
const connector = workbuddyConnector
  ? JSON.parse(await readFile(new URL('../integrations/workbuddy/mcp.json', import.meta.url), 'utf8'))
  : undefined;
await runLauncherAcceptance({
  reportPath: process.env.QDRANT_PUBLIC_ACCEPTANCE_REPORT,
  ...publicLauncherSpecs(launcher, connector),
  handshakeOnly: process.argv.includes('--handshake-only'),
});
