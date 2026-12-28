// The bundled host module must bind one storage route per profile:
// legacy MCP through the published launcher, or one explicit Owner mode.
// Mirror the pack staging (#qdrant-native) from the native package and run
// the real plugin selection through a recording Host context.

import assert from 'node:assert/strict'
import { copyFile, mkdir, readFile, rm } from 'node:fs/promises'
import { isAbsolute } from 'node:path'
import test, { after, before } from 'node:test'
import { fileURLToPath, pathToFileURL } from 'node:url'

const bundleDir = fileURLToPath(new URL('../integrations/dsh/bundle/', import.meta.url))
const nativeSource = fileURLToPath(new URL('../integrations/dsh/native/index.js', import.meta.url))
const stagedNative = `${bundleDir}native/index.js`

// The pack step builds `#qdrant-native` from the native package source; this
// staged tree is generated for the suite and never committed.
let bundle

before(async () => {
  await mkdir(`${bundleDir}native`, { recursive: true })
  await copyFile(nativeSource, stagedNative)
  bundle = await import(pathToFileURL(`${bundleDir}index.js`).href)
})

after(async () => {
  await rm(`${bundleDir}native`, { recursive: true, force: true })
})

const recordingContext = () => {
  const plugins = []
  const listeners = new Set()
  const mcpRuntime = { name: 'mcp-client', fibers: new Set() }
  const register = (fiber) => {
    fiber.runtime ??= mcpRuntime
    mcpRuntime.fibers.add(fiber)
    for (const listener of listeners) listener(fiber)
  }
  return {
    plugins,
    register,
    ctx: {
      tools: { getAll: () => [] },
      on: (event, listener, options) => {
        assert.equal(event, 'internal/plugin')
        assert.equal(options.global, true)
        listeners.add(listener)
        return () => listeners.delete(listener)
      },
      registry: { values: () => [mcpRuntime] },
      plugin: async (module, settings) => {
        if (settings?.serverName === 'qdrant-memory') {
          mcpRuntime.callback = module.apply
          register({ config: settings })
        }
        plugins.push({ module, settings })
      },
    },
  }
}

/**
 * Owner activation resolves its endpoint through the runtime environment, so
 * the two Owner-mode tests run with a synthetic but strictly validated target.
 */
const withOwnerTargetEnv = (tests) => {
  const restored = { ...process.env }
  process.env.QDRANT_MEMORY_RUNTIME_PYTHON = process.execPath
  process.env.QDRANT_MEMORY_DSH_OWNER_URL = 'https://synthetic-owner.example/mcp'
  process.env.QDRANT_MEMORY_DSH_OWNER_TOKEN = 'synthetic-test-credential-'.repeat(3)
  after(() => {
    for (const key of ['QDRANT_MEMORY_RUNTIME_PYTHON', 'QDRANT_MEMORY_DSH_OWNER_URL', 'QDRANT_MEMORY_DSH_OWNER_TOKEN']) {
      delete process.env[key]
    }
    Object.assign(process.env, restored)
  })
  return tests()
}

withOwnerTargetEnv(() => {
  test('the bundle enforces its Node.js version boundary', () => {
    for (const version of ['22.23.2', '24.21.9', '24.22.2', '25.0.0', '26.12.9', '26.13.0']) {
      assert.throws(() => bundle.validateNodeVersion(version), /Qdrant Memory for DSH requires Node.js \^24\.22\.3 or >=26\.13\.1/u, version)
    }
    for (const version of ['24.22.3', '24.23.0', '26.13.1', '26.14.0', '27.0.0']) {
      assert.doesNotThrow(() => bundle.validateNodeVersion(version), version)
    }
    // The actual running Node is checked at import through the same function.
    assert.doesNotThrow(() => bundle.validateNodeVersion())
  })

  test('the bundle defaults to legacy mode with all three switches off', () => {
    assert.equal(bundle.Config({}).mode, 'legacy')
    const config = bundle.Config({})
    for (const key of ['auto_capture', 'auto_recall', 'memory_injection']) {
      assert.equal(config[key].enabled, false)
    }
  })

  test('legacy mode registers the published launcher through npx', async () => {
    const { ctx, plugins } = recordingContext()
    await bundle.apply(ctx, bundle.Config({}))
    const host = await readFile(`${bundleDir}index.js`, 'utf8')
    const pin = host.match(/@cnkang\/qdrant-memory-launcher@[^']+/u)
    assert.ok(pin, 'bundle/index.js must pin one launcher version')
    assert.equal(plugins.length, 1)
    assert.equal(plugins[0].settings.transport, 'stdio')
    assert.equal(plugins[0].settings.serverName, 'qdrant-memory')
    assert.deepEqual(
      plugins[0].settings.args,
      ['-y', pin[0], 'mcp', 'dsh'],
    )
  })

  test('legacy mode refuses automation before another transport starts', async () => {
    const config = bundle.Config({})
    await assert.rejects(
      bundle.apply(recordingContext().ctx, { ...config, auto_capture: { ...config.auto_capture, enabled: true } }),
      /Select native-owner or unified-owner/u,
    )
  })

  test('unknown storage modes stay rejected', async () => {
    await assert.rejects(
      bundle.apply(recordingContext().ctx, { ...bundle.Config({}), mode: 'unified' }),
      /Unknown Qdrant Memory storage mode/u,
    )
  })

  test('an existing qdrant-memory tool route blocks both Owner modes', async () => {
    const plugins = []
    const ctx = {
      tools: { getAll: () => [{ name: 'mcp__qdrant-memory__qdrant_memory_search' }] },
      plugin: async (module, settings) => { plugins.push({ module, settings }) },
    }
    for (const mode of ['native-owner', 'unified-owner']) {
      await assert.rejects(
        bundle.apply(ctx, { ...bundle.Config({}), mode }),
        /Remove the existing qdrant-memory MCP route/u,
      )
    }
    assert.equal(plugins.length, 0)
  })

  test('unavailable tool or plugin registries fail closed before either Owner mode starts', async () => {
    for (const mode of ['native-owner', 'unified-owner']) {
      const { ctx, plugins } = recordingContext()
      ctx.tools.getAll = () => { throw new Error('root registry unavailable') }
      await assert.rejects(bundle.apply(ctx, { ...bundle.Config({}), mode }), /root registry unavailable/u)
      ctx.tools.getAll = () => []
      delete ctx.registry
      await assert.rejects(bundle.apply(ctx, { ...bundle.Config({}), mode }), /Cannot verify the DSH plugin registry/u)
      assert.equal(plugins.length, 0)
    }
  })

  test('a reconnecting legacy route without current tools also blocks Owner activation', async () => {
    const reconnecting = {
      values: () => [{ name: 'mcp-client', fibers: [{ config: { serverName: 'qdrant-memory' } }] }],
    }
    await assert.rejects(
      bundle.apply(
        { tools: { getAll: () => [] }, registry: reconnecting },
        { ...bundle.Config({}), mode: 'native-owner' },
      ),
      /Remove the existing qdrant-memory MCP route/u,
    )
  })

  test('native-owner activates the native plugin alone', async () => {
    assert.ok(isAbsolute(process.env.QDRANT_MEMORY_RUNTIME_PYTHON))
    const { ctx, plugins, register } = recordingContext()
    await bundle.apply(ctx, { ...bundle.Config({}), mode: 'native-owner' })
    assert.equal(plugins.length, 1)
    assert.equal(plugins[0].module.name, 'qdrant-memory-dsh-native')
    assert.throws(
      () => register({ config: { serverName: 'qdrant-memory', transport: 'stdio' } }),
      /only one qdrant-memory MCP route/u,
    )
  })

  test('unified-owner binds the Runtime stdio bridge and native plugin to the same Owner', async () => {
    const { ctx, plugins, register } = recordingContext()
    await bundle.apply(ctx, { ...bundle.Config({}), mode: 'unified-owner' })
    assert.equal(plugins.length, 2)
    assert.equal(plugins[0].settings.transport, 'stdio')
    assert.equal(plugins[0].settings.command, process.env.QDRANT_MEMORY_RUNTIME_PYTHON)
    assert.ok(plugins[0].settings.args.includes('remote-mcp'))
    assert.equal(plugins[0].settings.args[plugins[0].settings.args.indexOf('--url') + 1], process.env.QDRANT_MEMORY_DSH_OWNER_URL)
    assert.equal(plugins[0].settings.failOnStartupError, true)
    assert.equal(plugins[0].settings.headers, undefined)
    assert.ok(!plugins[0].settings.args.includes(process.env.QDRANT_MEMORY_DSH_OWNER_TOKEN))
    assert.equal(plugins[0].settings.env.QDRANT_MEMORY_DSH_OWNER_TOKEN, process.env.QDRANT_MEMORY_DSH_OWNER_TOKEN)
    assert.equal(plugins[1].module.name, 'qdrant-memory-dsh-native')
    assert.throws(
      () => register({ config: { serverName: 'qdrant-memory', transport: 'stdio' } }),
      /only one qdrant-memory MCP route/u,
    )
  })

  test('a second MCP module cannot impersonate the allowed registration', async () => {
    const { ctx, plugins, register } = recordingContext()
    ctx.plugin = async (module, settings) => {
      register({ runtime: { name: module.name, callback: () => {} }, config: settings })
      plugins.push(module)
    }
    await assert.rejects(
      bundle.apply(ctx, { ...bundle.Config({}), mode: 'unified-owner' }),
      /only one qdrant-memory MCP route/u,
    )
    assert.equal(plugins.length, 0)
  })

  test('unified-owner compares the registered route with the normalized Owner endpoint', async () => {
    const previous = process.env.QDRANT_MEMORY_DSH_OWNER_URL
    process.env.QDRANT_MEMORY_DSH_OWNER_URL = 'https://Owner.Example:443/mcp'
    try {
      const { ctx, plugins } = recordingContext()
      await bundle.apply(ctx, { ...bundle.Config({}), mode: 'unified-owner' })
      const { args } = plugins[0].settings
      assert.equal(args[args.indexOf('--url') + 1], 'https://owner.example/mcp')
    } finally {
      if (previous === undefined) delete process.env.QDRANT_MEMORY_DSH_OWNER_URL
      else process.env.QDRANT_MEMORY_DSH_OWNER_URL = previous
    }
  })

  test('invalid Owner target validation does not leave a late-route guard installed', async () => {
    const previous = process.env.QDRANT_MEMORY_DSH_OWNER_URL
    process.env.QDRANT_MEMORY_DSH_OWNER_URL = 'http://owner.example/mcp'
    try {
      const { ctx, register } = recordingContext()
      await assert.rejects(
        bundle.apply(ctx, { ...bundle.Config({}), mode: 'native-owner' }),
        /HTTPS \/mcp URL/u,
      )
      assert.doesNotThrow(() => register({ config: { serverName: 'qdrant-memory', transport: 'stdio' } }))
    } finally {
      if (previous === undefined) delete process.env.QDRANT_MEMORY_DSH_OWNER_URL
      else process.env.QDRANT_MEMORY_DSH_OWNER_URL = previous
    }
  })
})
