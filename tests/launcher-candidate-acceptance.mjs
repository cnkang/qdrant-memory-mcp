/** Candidate evidence only. The public npm harness does not import this entry point. */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { constants } from 'node:fs';
import { lstat, mkdtemp, open, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { isAbsolute, join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { runLauncherAcceptance } from './launcher-acceptance.mjs';

const { LAUNCHER_CANDIDATE_SHA: sourceSha, LAUNCHER_CANDIDATE_SHA256: sha256,
  LAUNCHER_CANDIDATE_INTEGRITY: integrity } = process.env;
const packageName = '@cnkang/qdrant-memory-launcher';
const maxArchive = 4 * 1024 * 1024;

async function readRegular(path, maxBytes) {
  const flags = constants.O_RDONLY | (constants.O_NOFOLLOW ?? 0) | (constants.O_NONBLOCK ?? 0);
  const file = await open(path, flags);
  try {
    const info = await file.stat({ bigint: true });
    const entry = await lstat(path, { bigint: true });
    // Some platforms have no open-time no-follow flag. Compare the opened
    // handle to the directory entry, then never reopen the original path.
    assert.ok(info.isFile() && entry.isFile() && info.dev === entry.dev && info.ino === entry.ino
      && info.size <= BigInt(maxBytes), 'Expected a bounded, unchanged regular candidate file');
    const buffer = Buffer.alloc(maxBytes + 1);
    let offset = 0;
    while (offset < buffer.length) {
      const { bytesRead } = await file.read(buffer, offset, buffer.length - offset, offset);
      if (!bytesRead) break;
      offset += bytesRead;
    }
    assert.ok(offset <= maxBytes && BigInt(offset) === info.size, 'Candidate file size changed during read');
    return buffer.subarray(0, offset);
  } finally {
    await file.close();
  }
}

export async function verifyCandidate(directory, expected) {
  assert.ok(typeof directory === 'string' && isAbsolute(directory), 'Expected an absolute candidate artifact directory');
  assert.match(expected.sourceSha ?? '', /^[0-9a-f]{40}$/);
  assert.match(expected.sha256 ?? '', /^[0-9a-f]{64}$/);
  assert.match(expected.integrity ?? '', /^sha512-[A-Za-z0-9+/]{86}==$/);
  const evidence = await readRegular(resolve(directory, 'candidate.json'), 16 * 1024);
  const manifest = JSON.parse(evidence.toString('utf8'));
  assert.equal(manifest.kind, 'launcher-candidate');
  assert.equal(manifest.name, packageName);
  assert.equal(manifest.source_sha, expected.sourceSha);
  assert.match(manifest.version, /^\d+\.\d+\.\d+-rc\.\d+$/);
  assert.equal(manifest.sha256, expected.sha256);
  assert.equal(manifest.integrity, expected.integrity);
  assert.equal(manifest.filename, `cnkang-qdrant-memory-launcher-${manifest.version}.tgz`);
  const bytes = await readRegular(resolve(directory, manifest.filename), maxArchive);
  assert.equal(bytes.length, manifest.size);
  assert.equal(createHash('sha256').update(bytes).digest('hex'), expected.sha256);
  assert.equal('sha512-' + createHash('sha512').update(bytes).digest('base64'), expected.integrity);
  return { bytes, manifest };
}

export async function withVerifiedCandidate(directory, expected, action) {
  const { bytes, manifest } = await verifyCandidate(directory, expected);
  const stage = await mkdtemp(join(tmpdir(), 'qdrant-verified-launcher-'));
  try {
    // npm consumes the verified bytes, not the original download path.
    const path = join(stage, manifest.filename);
    await writeFile(path, bytes, { flag: 'wx', mode: 0o600 });
    return await action(path, manifest);
  } finally {
    await rm(stage, { recursive: true, force: true });
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  await withVerifiedCandidate(process.env.LAUNCHER_CANDIDATE_DIR, { sourceSha, sha256, integrity },
    (path, manifest) => runLauncherAcceptance({ spec: path, candidate: manifest,
      reportPath: process.env.LAUNCHER_CANDIDATE_REPORT,
      handshakeOnly: process.argv.includes('--handshake-only') }));
}
