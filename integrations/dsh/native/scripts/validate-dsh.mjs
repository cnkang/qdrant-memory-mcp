import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { SUPPORTED_DSH_RELEASE } from '../index.js'
const packageJsonPath = process.env.QDRANT_MEMORY_DSH_PACKAGE_JSON
  ?? new URL('../node_modules/@deepseek-ai/dsh/package.json', import.meta.url)
const packageJson = JSON.parse(readFileSync(
  packageJsonPath,
  'utf8',
))
const version = packageJson.version
assert.equal(version, SUPPORTED_DSH_RELEASE, `the native validation lane must use DSH ${SUPPORTED_DSH_RELEASE}`)
