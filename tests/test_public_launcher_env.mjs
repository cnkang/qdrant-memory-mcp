import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { verifyCandidate, withVerifiedCandidate } from './launcher-candidate-acceptance.mjs';
import {
  createAcceptanceChildEnvironment,
  createPublicNpmEnvironment,
  publicLauncherSpecs,
} from './public-launcher-env.mjs';

test('acceptance children inherit only OS launch variables and explicit paths', () => {
  const env = createAcceptanceChildEnvironment({
    PATH: '/usr/bin',
    SystemRoot: 'C:\\Windows',
    HOME: '/Users/example',
    AWS_BEARER_TOKEN_BEDROCK: 'synthetic-bedrock-token',
    SOAK_LLM_API_KEY: 'synthetic-cloud-key',
    NODE_OPTIONS: '--require ./untrusted-hook.js',
    npm_config_userconfig: '/Users/example/.npmrc',
  }, {
    HOME: '/tmp/isolated-home',
    QDRANT_MEMORY_MANAGED_ROOT: '/tmp/managed-root',
  });

  assert.deepEqual(env, {
    PATH: '/usr/bin',
    SystemRoot: 'C:\\Windows',
    HOME: '/tmp/isolated-home',
    QDRANT_MEMORY_MANAGED_ROOT: '/tmp/managed-root',
  });
  assert.throws(
    () => createAcceptanceChildEnvironment({}, { SOAK_LLM_API_KEY: 'synthetic-cloud-key' }),
    /cannot include credential variables/,
  );
});

test('public npm acceptance strips inherited credentials and npm configuration', async t => {
  const sandbox = await createPublicNpmEnvironment('/tmp/disposable-profile', {
    platform: 'linux',
    sourceEnv: {
      PATH: '/usr/bin',
      QDRANT_MEMORY_MANAGED_ROOT: '/real-profile',
      AWS_BEARER_TOKEN_BEDROCK: 'synthetic-secret-sentinel',
      OPENAI_API_KEY: 'synthetic-secret-sentinel',
      GITHUB_TOKEN: 'synthetic-secret-sentinel',
      NPM_TOKEN: 'synthetic-secret-sentinel',
      HTTPS_PROXY: 'https://user:synthetic-secret-sentinel@proxy.example',
      NODE_OPTIONS: '--require ./untrusted-hook.js',
      NPM_CONFIG_USERCONFIG: '/user/home/.npmrc',
      QDRANT_PUBLIC_ACCEPTANCE_REPORT: '/private/report.json',
    },
  });
  t.after(sandbox.cleanup);

  assert.deepEqual(Object.keys(sandbox.env).sort(), [
    'HOME', 'NO_UPDATE_NOTIFIER', 'PATH', 'QDRANT_MEMORY_MANAGED_ROOT',
    'TEMP', 'TMP', 'TMPDIR', 'USERPROFILE', 'npm_config_cache',
    'npm_config_globalconfig', 'npm_config_registry', 'npm_config_update_notifier',
    'npm_config_userconfig',
  ].sort());
  assert.equal(sandbox.env.QDRANT_MEMORY_MANAGED_ROOT, '/tmp/disposable-profile');
  assert.equal(sandbox.env.npm_config_registry, 'https://registry.npmjs.org/');
  assert.equal(sandbox.env.HOME, sandbox.cwd);
  assert.equal(await readFile(sandbox.env.npm_config_userconfig, 'utf8'), '');
  assert.equal(await readFile(sandbox.env.npm_config_globalconfig, 'utf8'), '');
});

test('Windows acceptance retains only required process-launch variables', async t => {
  const sandbox = await createPublicNpmEnvironment('C:\\temp\\disposable-profile', {
    platform: 'win32',
    sourceEnv: {
      PATH: 'C:\\Windows\\System32',
      SystemRoot: 'C:\\Windows',
      WINDIR: 'C:\\Windows',
      ComSpec: 'C:\\Windows\\System32\\cmd.exe',
      PATHEXT: '.COM;.EXE;.BAT;.CMD',
      SystemDrive: 'C:',
      AWS_BEARER_TOKEN_BEDROCK: 'synthetic-secret-sentinel',
      npm_config_registry: 'https://private.example/',
    },
  });
  t.after(sandbox.cleanup);

  assert.equal(sandbox.env.APPDATA, `${sandbox.cwd}/AppData/Roaming`);
  assert.equal(sandbox.env.LOCALAPPDATA, `${sandbox.cwd}/AppData/Local`);
  assert.equal(sandbox.env.HOMEDRIVE, 'C:');
  assert.equal(sandbox.env.HOMEPATH, sandbox.cwd);
  assert.equal(sandbox.env.SystemRoot, 'C:\\Windows');
  assert.equal(sandbox.env.ComSpec, 'C:\\Windows\\System32\\cmd.exe');
  assert.equal(sandbox.env.AWS_BEARER_TOKEN_BEDROCK, undefined);
  assert.equal(sandbox.env.npm_config_registry, 'https://registry.npmjs.org/');
});

test('both launcher acceptance modes route children through the isolated environment', async () => {
  const source = await readFile(new URL('./launcher-acceptance.mjs', import.meta.url), 'utf8');
  assert.equal((source.match(/\bspawn\s*\(/g) ?? []).length, 1);
  assert.match(source, /env:\s*npmEnvironment\.env/);
  assert.doesNotMatch(source, /\.\.\.process\.env|stderrDetail|line\.slice\(0,\s*200\)/);
});

test('only the candidate build SHA and exact bytes can be passed to npm', async () => {
  const dir = await mkdtemp(join(tmpdir(), 'launcher-candidate-test-'));
  const blob = Buffer.from('synthetic launched bytes');
  const expected = {
    sourceSha: 'c'.repeat(40),
    sha256: createHash('sha256').update(blob).digest('hex'),
    integrity: 'sha512-' + createHash('sha512').update(blob).digest('base64'),
  };
  const filename = 'cnkang-qdrant-memory-launcher-0.1.0-rc.999.tgz';
  const path = join(dir, filename);
  const manifestPath = join(dir, 'candidate.json');
  const manifest = { kind: 'launcher-candidate', name: '@cnkang/qdrant-memory-launcher',
    source_sha: expected.sourceSha, sha256: expected.sha256, integrity: expected.integrity,
    version: '0.1.0-rc.999', filename, size: blob.length };
  try {
    await writeFile(manifestPath, JSON.stringify(manifest));
    await writeFile(path, blob);
    assert.deepEqual(await verifyCandidate(dir, expected), { bytes: blob, manifest });
    let stagedPath;
    await withVerifiedCandidate(dir, expected, async (verifiedPath, verifiedManifest) => {
      stagedPath = verifiedPath;
      assert.notEqual(stagedPath, path);
      assert.deepEqual(verifiedManifest, manifest);
      await writeFile(path, Buffer.alloc(blob.length));
      assert.deepEqual(await readFile(stagedPath), blob);
    });
    await assert.rejects(readFile(stagedPath), { code: 'ENOENT' });
    await writeFile(path, blob);
    await assert.rejects(verifyCandidate(dir, { ...expected, sourceSha: 'd'.repeat(40) }));
    await assert.rejects(verifyCandidate(dir, { ...expected, sha256: 'a'.repeat(64) }));
    await writeFile(path, Buffer.alloc(blob.length));
    await assert.rejects(verifyCandidate(dir, expected));
    await writeFile(manifestPath, JSON.stringify({ ...manifest, filename: '../outside.tgz' }));
    await assert.rejects(verifyCandidate(dir, expected));
    await writeFile(manifestPath, Buffer.alloc(16 * 1024 + 1));
    await assert.rejects(verifyCandidate(dir, expected), /bounded/);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});

test('public acceptance cannot select a local candidate artifact', async () => {
  const source = await readFile(new URL('./public-launcher-acceptance.mjs', import.meta.url), 'utf8');
  assert.match(source, /launcher-source\.json/);
  assert.match(source, /\.\.\.publicLauncherSpecs\(launcher, connector\)/);
  assert.doesNotMatch(source, /LAUNCHER_CANDIDATE|verifyCandidate|--package/);
});

test('explicit WorkBuddy launcher selection keeps DSH on its legacy pin', () => {
  const name = '@cnkang/qdrant-memory-launcher';
  const legacy = { name, version: '0.1.0-rc.15' };
  const config = spec => ({ mcpServers: { 'qdrant-memory': { args: ['-y', spec] } } });
  assert.deepEqual(publicLauncherSpecs(legacy), { spec: `${name}@0.1.0-rc.15` });
  assert.deepEqual(publicLauncherSpecs(legacy, config(`${name}@0.1.0-rc.16`)), {
    spec: `${name}@0.1.0-rc.15`,
    workbuddySpec: `${name}@0.1.0-rc.16`,
  });

  const malformedArgs = { mcpServers: { 'qdrant-memory': { args: { 1: `${name}@0.1.0-rc.16` } } } };
  for (const invalid of [null, {}, malformedArgs, config(undefined), config(`${name}@next`), config('./local.tgz')]) {
    assert.throws(() => publicLauncherSpecs(legacy, invalid), /WorkBuddy acceptance requires an exact/);
  }
});
