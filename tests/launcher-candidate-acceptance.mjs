/** Candidate evidence only. The public npm harness does not import this entry point. */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { lstat, readFile } from 'node:fs/promises';
import { isAbsolute, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { runLauncherAcceptance } from './launcher-acceptance.mjs';

const { LAUNCHER_CANDIDATE_SHA: sourceSha, LAUNCHER_CANDIDATE_SHA256: sha256,
  LAUNCHER_CANDIDATE_INTEGRITY: integrity } = process.env;
const packageName = '@cnkang/qdrant-memory-launcher';

export async function verifyCandidate(directory, expected) {
  assert.ok(typeof directory === 'string' && isAbsolute(directory), 'Expected an absolute candidate artifact directory');
  assert.match(expected.sourceSha ?? '', /^[0-9a-f]{40}$/);
  assert.match(expected.sha256 ?? '', /^[0-9a-f]{64}$/);
  assert.match(expected.integrity ?? '', /^sha512-[A-Za-z0-9+/]{86}==$/);
  const evidence = resolve(directory, 'candidate.json');
  const infoEvidence = await lstat(evidence);
  assert.ok(infoEvidence.isFile() && infoEvidence.size <= 16 * 1024);
  const manifest = JSON.parse(await readFile(evidence, 'utf8'));
  assert.equal(manifest.kind, 'launcher-candidate');
  assert.equal(manifest.name, packageName);
  assert.equal(manifest.source_sha, expected.sourceSha);
  assert.match(manifest.version, /^\d+\.\d+\.\d+-rc\.\d+$/);
  assert.equal(manifest.sha256, expected.sha256);
  assert.equal(manifest.integrity, expected.integrity);
  assert.equal(manifest.filename, `cnkang-qdrant-memory-launcher-${manifest.version}.tgz`);
  const path = resolve(directory, manifest.filename);
  const info = await lstat(path);
  assert.ok(info.isFile() && info.size === manifest.size && info.size <= 4 * 1024 * 1024);
  const bytes = await readFile(path);
  assert.equal(createHash('sha256').update(bytes).digest('hex'), expected.sha256);
  assert.equal('sha512-' + createHash('sha512').update(bytes).digest('base64'), expected.integrity);
  return { path, manifest };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const { path, manifest } = await verifyCandidate(process.env.LAUNCHER_CANDIDATE_DIR, { sourceSha, sha256, integrity });
  await runLauncherAcceptance({ spec: path, candidate: manifest,
    reportPath: process.env.LAUNCHER_CANDIDATE_REPORT,
    handshakeOnly: process.argv.includes('--handshake-only') });
}
