import assert from 'node:assert/strict'

const [major, minor, patch] = process.versions.node.split('.').map(Number)

assert.ok(
  (major === 24 && (minor > 22 || (minor === 22 && patch >= 3)))
    || major > 26 || (major === 26 && (minor > 13 || (minor === 13 && patch >= 1))),
  `the native DSH validation lane requires Node.js ^24.22.3 or >=26.13.1; received ${process.version}`,
)
