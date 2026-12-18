/** Shared real npm launcher contract. Entry points select public or prepublication bytes. */
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createInterface } from 'node:readline';
import { existsSync } from 'node:fs';
import { readFile, readdir, rm, writeFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { createPublicNpmEnvironment } from './public-launcher-env.mjs';

export async function runLauncherAcceptance({ spec, workbuddySpec = spec, handshakeOnly = false, candidate, reportPath }) {
  assert.ok(!candidate || workbuddySpec === spec, 'Candidate acceptance must use the same verified artifact for both hosts');
  const root = process.env.QDRANT_MEMORY_MANAGED_ROOT;
  assert.ok(root, 'Set QDRANT_MEMORY_MANAGED_ROOT to a disposable managed root');
  assert.ok(root.startsWith('/') || /^[A-Za-z]:[\\/]/.test(root), 'Managed root must be absolute');
  const npmEnvironment = await createPublicNpmEnvironment(root);
  const prefix = candidate
    ? ['-y', '--ignore-scripts', '--package', spec, '--', 'qdrant-memory-launcher']
    : ['-y', spec];
  const workbuddyPrefix = workbuddySpec === spec ? prefix : ['-y', workbuddySpec];
  const handshakeBudgetMs = 60000;
  const start = performance.now();

  // Ordered asynchronous steps: each promise waits for the previous one.
  const runSequentially = (items, action) => items.reduce(
    (previous, item) => previous.then(() => action(item)), Promise.resolve());

  // Node refuses to spawn .bat/.cmd files directly (CVE-2024-27980 fix). On
  // Windows, run npm's npx CLI through the current node binary instead: that is
  // exactly what the npx shim starts, and no shell is involved on any platform.
  function npxCommand(args) {
    if (process.platform !== 'win32') return { command: 'npx', args };
    const nodeRoot = dirname(process.execPath);
    const cli = [
      join(nodeRoot, 'node_modules', 'npm', 'bin', 'npx-cli.js'),
      join(nodeRoot, 'lib', 'node_modules', 'npm', 'bin', 'npx-cli.js'),
    ].find(candidate => existsSync(candidate));
    assert.ok(cli, 'npx-cli.js was not found next to the Node.js installation; use a standard Node.js 20+ installation');
    return { command: process.execPath, args: [cli, ...args] };
  }

  function spawnNpx(args, options = {}) {
    const resolved = npxCommand(args);
    return spawn(resolved.command, resolved.args, {
      ...options,
      cwd: npmEnvironment.cwd,
      env: npmEnvironment.env,
    });
  }

  function launch(host, extra = []) {
    const launcherArgs = host === 'workbuddy' ? workbuddyPrefix : prefix;
    const child = spawnNpx([...launcherArgs, 'mcp', host, ...extra], {
      stdio: ['pipe', 'pipe', 'pipe'],
      windowsHide: true,
    });
    const responses = new Map();
    let stdoutBytes = 0;
    let stderrBytes = 0;
    let npmErrorCode = null;
    const knownNpmErrorCodes = new Set([
      'EACCES', 'EBADENGINE', 'E404', 'EAI_AGAIN', 'ECONNREFUSED', 'ECONNRESET',
      'EEXIST', 'ENOENT', 'ENOTFOUND', 'EPERM', 'ERESOLVE', 'ETARGET', 'EUSAGE',
    ]);
    child.stdout.on('data', chunk => { stdoutBytes += chunk.length; });
    child.stderr.on('data', chunk => {
      stderrBytes += chunk.length;
      const match = chunk.toString().match(/npm (?:ERR!|error) code ([A-Z0-9_]+)/i);
      const code = match?.[1]?.toUpperCase();
      if (knownNpmErrorCodes.has(code)) npmErrorCode = code;
    });
    const diagnosticSummary = () => {
      const fields = [`stdout_bytes=${stdoutBytes}`, `stderr_bytes=${stderrBytes}`];
      if (npmErrorCode) fields.push(`npm_error_code=${npmErrorCode}`);
      return ` (${fields.join(', ')})`;
    };
    const failPending = error => {
      for (const pending of responses.values()) pending.reject(error);
      responses.clear();
    };
    child.once('error', error => {
      failPending(new Error(`Could not start ${host} launcher via npx (${error.code ?? 'unknown error'})${diagnosticSummary()}`));
    });
    child.once('close', (code, signal) => {
      if (responses.size) failPending(new Error(`${host} launcher via npx exited before responding (code ${code}, signal ${signal})${diagnosticSummary()}`));
    });
    child.stdin.on('error', error => {
      failPending(new Error(`Could not send MCP request to ${host} launcher via npx (${error.code ?? 'unknown error'})${diagnosticSummary()}`));
    });
    const lines = createInterface({ input: child.stdout });
    lines.on('line', line => {
      let message;
      try { message = JSON.parse(line); }
      catch { throw new Error('Launcher stdout is not protocol-only JSON'); }
      if (message.id !== undefined) responses.get(message.id)?.resolve(message);
    });
    let id = 0;
    async function request(method, params, timeoutMs = 30000) {
      const current = ++id;
      if (child.exitCode !== null || child.signalCode !== null) {
        throw new Error(`${host} launcher via npx exited before ${method} (code ${child.exitCode}, signal ${child.signalCode})${diagnosticSummary()}`);
      }
      let timer;
      const response = new Promise((accept, reject) => {
        responses.set(current, { resolve: accept, reject });
        timer = setTimeout(() => reject(new Error(`Timed out waiting for ${method} from ${host} launcher${diagnosticSummary()}`)), timeoutMs);
      });
      try {
        child.stdin.write(JSON.stringify({ jsonrpc: '2.0', id: current, method, params }) + '\n');
        return await response;
      } finally { clearTimeout(timer); responses.delete(current); }
    }
    async function initialize() {
      const response = await request('initialize', { protocolVersion: '2025-11-25', capabilities: {}, clientInfo: { name: 'public-acceptance', version: '1' } }, handshakeBudgetMs);
      assert.ok(response.result?.serverInfo?.name === 'qdrant-memory-managed', 'MCP initialize returned an unexpected server');
      child.stdin.write(JSON.stringify({ jsonrpc: '2.0', method: 'notifications/initialized' }) + '\n');
      return response;
    }
    async function tools() {
      const names = (await request('tools/list', {})).result.tools.map(tool => tool.name).sort();
      const expected = ['qdrant_memory_add', 'qdrant_memory_delete', 'qdrant_memory_search', 'qdrant_memory_update'];
      assert.ok(names.length === expected.length && names.every((name, index) => name === expected[index]), 'MCP tool list did not match the expected contract');
    }
    async function call(name, args) {
      const response = await request('tools/call', { name: 'qdrant_memory_' + name, arguments: args });
      assert.ok(!response.error, 'MCP tool call returned an error');
      return response.result;
    }
    async function close() {
      child.stdin.end();
      await new Promise((accept, reject) => {
        const timer = setTimeout(() => { child.kill('SIGKILL'); reject(new Error('Managed process did not unload')); }, 15000);
        child.once('close', code => { clearTimeout(timer); code === 0 ? accept() : reject(new Error(`Managed process failed with code ${code}`)); });
      });
    }
    return { child, request, initialize, tools, call, close };
  }

  function parseJsonWithoutEchoingInput(value, message) {
    try { return JSON.parse(value); }
    catch { throw new Error(message); }
  }

  function parseToolResult(result) {
    const value = result.content?.[0]?.text;
    assert.equal(typeof value, 'string', 'MCP tool returned no text result');
    return parseJsonWithoutEchoingInput(value, 'MCP tool returned invalid JSON');
  }

  async function waitReady(session, label) {
    const budget = Number(process.env.QDRANT_PUBLIC_ACCEPTANCE_WAIT_MS || 60 * 60 * 1000);
    const deadline = performance.now() + budget;
    async function poll() {
      const result = await session.call('search', { query: 'readiness' });
      if (!result.isError) return;
      const text = String(result.content?.[0]?.text ?? '');
      // Surface the launcher's bounded failure state (including its stage) so a
      // cold-install failure is diagnosable from CI logs instead of generic.
      assert.ok(text.includes('Preparing'), `${label}: unexpected preparation failure: ${text.slice(0, 400)}`);
      assert.ok(performance.now() < deadline, `${label}: preparation still running after ${Math.round(budget / 1000)}s`);
      await new Promise(resolve => setTimeout(resolve, 250));
      return poll();
    }
    return poll();
  }

  async function prepareDsh() {
    const prepare = spawnNpx([...prefix, 'prepare', 'dsh'], {
      stdio: ['ignore', 'pipe', 'pipe'],
      windowsHide: true,
    });
    let out = '';
    prepare.stdout.on('data', bytes => { out = (out + bytes.toString()).slice(-4096); });
    prepare.stderr.resume();
    await new Promise((accept, reject) => {
      const timer = setTimeout(() => { prepare.kill('SIGKILL'); reject(new Error('prepare dsh timed out')); }, 20 * 60 * 1000);
      prepare.once('close', code => { clearTimeout(timer); code === 0 ? accept() : reject(new Error(`prepare dsh failed with code ${code}`)); });
    });
    const last = out.trim().split('\n').at(-1);
    assert.ok(last === JSON.stringify({ ready: true, host: 'dsh' }), 'prepare dsh did not confirm readiness');
  }

  async function cleanupAcceptance() {
    await npmEnvironment.cleanup();
    if (process.env.QDRANT_PUBLIC_ACCEPTANCE_KEEP !== '1') {
      await rm(root, { recursive: true, force: true }).catch(() => {});
    }
  }

  const report = { ...(candidate ? { candidate } : {}), passed: false, launcher: spec,
    ...(workbuddySpec !== spec ? { workbuddy_launcher: workbuddySpec } : {}), handshake_budget_ms: handshakeBudgetMs, handshake_dsh_ms: null, handshake_workbuddy_ms: null, unprepared_probe_clean: false, workbuddy: false, dsh: false, no_write_replay: false, fresh_process_persistence: false, aborted_preparation_resumed: false };

  async function writeReport() {
    if (reportPath) await writeFile(reportPath, JSON.stringify(report, null, 2) + '\n');
  }

  // Phase A: an unprepared DSH probe must stay protocol-only and clean. It must
  // not download, must not fake an installation and must refuse the write.
  {
    const began = performance.now();
    const session = launch('dsh');
    await session.initialize();
    await session.tools();
    report.handshake_dsh_ms = Math.round(performance.now() - began);
    const attempted = await session.call('add', { text: 'Synthetic unprepared probe text' });
    assert.equal(attempted.isError, true, 'unprepared probe must not report success');
    assert.ok(/preparation failed|Preparing|No operation/i.test(attempted.content?.[0]?.text ?? ''), 'unprepared add returned an unexpected error');
    await session.close();
    const programRoot = join(root, 'programs');
    if (existsSync(programRoot)) {
      await runSequentially(await readdir(programRoot), async entry => {
        const files = await readdir(join(programRoot, entry));
        assert.ok(!files.includes('.provision.lock'), 'probe must not leave a provisioning lock');
        assert.ok(!files.includes('installed.json'), 'probe must not fake an installation');
      });
    }
    report.unprepared_probe_clean = true;
    console.log(JSON.stringify({ phase: 'unprepared-dsh-probe', clean: true, handshake_ms: report.handshake_dsh_ms }));
  }

  // Phase B: the exact connector command. The handshake must fit the connector
  // timeout while preparation starts in the background. A pending write must be
  // refused, never queued. Closing aborts the background preparation.
  {
    const began = performance.now();
    const session = launch('workbuddy', ['--auto-setup']);
    await session.initialize();
    await session.tools();
    report.handshake_workbuddy_ms = Math.round(performance.now() - began);
    const pending = await session.call('add', { text: 'Synthetic queued write must never appear' });
    assert.equal(pending.isError, true, 'auto-setup add must not report success before readiness');
    await session.close();
    for (const [name, value] of Object.entries({ dsh: report.handshake_dsh_ms, workbuddy: report.handshake_workbuddy_ms })) {
      assert.ok(value < handshakeBudgetMs, `${name} handshake exceeded budget: ${value}ms`);
    }
    console.log(JSON.stringify({ phase: 'connector-command', handshake_ms: report.handshake_workbuddy_ms }));
    if (handshakeOnly) {
      report.passed = true;
      report.no_write_replay = true;
      await writeReport();
      console.log(JSON.stringify({ report }, null, 2));
      await cleanupAcceptance();
      return report;
    }
  }

  // Phase C: the connector command resumes the preparation that the aborted
  // probe interrupted, then serves real CRUD with fresh-process persistence.
  {
    const session = launch('workbuddy', ['--auto-setup']);
    const began = performance.now();
    await session.initialize();
    await session.tools();
    await waitReady(session, 'workbuddy');
    report.aborted_preparation_resumed = true;
    const absent = await session.call('search', { query: 'Synthetic queued write must never appear' });
    assert.equal(parseToolResult(absent).memories.length, 0, 'a refused write must never execute later');
    const text = 'Synthetic public-launcher workbuddy preference';
    const created = parseToolResult(await session.call('add', { text }));
    await session.close();
    const second = launch('workbuddy');
    await second.initialize();
    await waitReady(second, 'workbuddy');
    const found = parseToolResult(await second.call('search', { query: text }));
    assert.ok(found.memories.some(m => m.id === created.id), 'fresh process must recall the saved memory');
    await second.call('update', { id: created.id, text: text + ' updated' });
    await second.close();
    const third = launch('workbuddy');
    await third.initialize();
    await waitReady(third, 'workbuddy');
    const updated = parseToolResult(await third.call('search', { query: text }));
    assert.ok(updated.memories.some(m => m.id === created.id && m.text.endsWith('updated')));
    await third.call('delete', { id: created.id });
    const gone = parseToolResult(await third.call('search', { query: text }));
    assert.ok(!gone.memories.some(m => m.id === created.id), 'deleted memory must disappear');
    await third.close();
    report.workbuddy = true;
    report.no_write_replay = true;
    report.fresh_process_persistence = true;
    console.log(JSON.stringify({ phase: 'workbuddy-resumed', handshake_ms: Math.round(performance.now() - began), persistence: true }));
  }

  // Phase D: DSH uses an explicit prepare step before the serving connection.
  {
    await prepareDsh();
    const text = 'Synthetic public-launcher dsh preference';
    const first = launch('dsh');
    await first.initialize();
    await first.tools();
    await waitReady(first, 'dsh');
    const created = parseToolResult(await first.call('add', { text }));
    await first.close();
    const second = launch('dsh');
    await second.initialize();
    await waitReady(second, 'dsh');
    const found = parseToolResult(await second.call('search', { query: text }));
    assert.ok(found.memories.some(m => m.id === created.id));
    const removed = await second.call('delete', { id: created.id });
    assert.equal(removed.isError ?? false, false, 'delete must not report an error');
    const after = parseToolResult(await second.call('search', { query: text }));
    assert.ok(!after.memories.some(m => m.id === created.id), 'deleted memory must be absent');
    await second.close();
    report.dsh = true;
    console.log(JSON.stringify({ phase: 'dsh', persistence: true }));
  }

  const workbuddyConfig = parseJsonWithoutEchoingInput(
    await readFile(join(root, 'profiles', 'workbuddy', 'local', 'qdrant-memory.json'), 'utf8'),
    'WorkBuddy acceptance profile configuration is invalid JSON',
  );
  const dshConfig = parseJsonWithoutEchoingInput(
    await readFile(join(root, 'profiles', 'dsh', 'local', 'qdrant-memory.json'), 'utf8'),
    'DSH acceptance profile configuration is invalid JSON',
  );
  assert.ok(workbuddyConfig.scope.agent_id === 'workbuddy', 'WorkBuddy acceptance profile scope is invalid');
  assert.ok(dshConfig.scope.agent_id === 'dsh', 'DSH acceptance profile scope is invalid');

  report.passed = true;
  report.elapsed_seconds = Math.round((performance.now() - start) / 1000);
  await writeReport();
  console.log(JSON.stringify({ report }, null, 2));
  await cleanupAcceptance();
  return report;
}
