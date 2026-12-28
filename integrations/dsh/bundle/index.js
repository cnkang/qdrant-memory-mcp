import Schema from '@deepseek-ai/schemastery'
import * as McpClient from '@deepseek-ai/dsh-mcp-client'
import * as Native from '#qdrant-native'

/** Reject a Node release outside the Bundle's engine contract before activation. */
export function validateNodeVersion(version = process.versions.node) {
  const [major, minor, patch] = version.split('.').map(Number)
  const supportedNode = (major === 24 && (minor > 22 || (minor === 22 && patch >= 3)))
    || major > 26 || (major === 26 && (minor > 13 || (minor === 13 && patch >= 1)))
  if (!supportedNode) {
    throw new Error('Qdrant Memory for DSH requires Node.js ^24.22.3 or >=26.13.1')
  }
}
validateNodeVersion()

export const name = 'qdrant-memory-dsh-bundle'
export const inject = ['tools']
export const Config = Schema.intersect([
  Native.Config,
  Schema.object({
    mode: Schema.union(['legacy', 'native-owner', 'unified-owner']).default('legacy'),
  }),
])

// The installed Bundle and Host can load different copies of the official
// MCP client. A matching name is sufficient to block a second client, never
// to authorize the Bundle's own registration.
function isMcpRuntime(runtime) {
  return runtime?.callback === McpClient.apply || runtime?.name === McpClient.name
}

/**
 * Whether the legacy qdrant-memory route is still active in this profile.
 * The supported DSH hosts list the selected registry through getAll(). Do not silently
 * treat an unavailable registry as empty. A reconnecting MCP client may
 * retain registered fibers even while its tools are temporarily absent.
 */
function legacyRouteRegistered(ctx) {
  if (ctx.tools.getAll().some((tool) => tool.name.startsWith('mcp__qdrant-memory__'))) return true
  if (typeof ctx.registry?.values !== 'function') throw new Error('Cannot verify the DSH plugin registry')
  for (const runtime of ctx.registry.values()) {
    if (!isMcpRuntime(runtime)) continue
    for (const fiber of runtime.fibers) {
      if (fiber.config?.serverName === 'qdrant-memory') return true
    }
  }
  return false
}

/** Keep late MCP registrations from creating a second storage route. */
function guardLateLegacyRoute(ctx, stdio) {
  let ownerRegistrationOpen = false
  let ownerRouteRegistered = false
  const allowedOwnerFibers = new WeakSet()
  const rejected = new WeakSet()
  // Cordis owns the listener for this plugin's lifetime; observe all scopes
  // so a later route cannot silently bypass the profile-wide Owner guard.
  ctx.on('internal/plugin', (fiber) => {
    if (!isMcpRuntime(fiber.runtime) || fiber.config?.serverName !== 'qdrant-memory') return
    if (allowedOwnerFibers.has(fiber)) return
    const route = fiber.config
    if (ownerRegistrationOpen && !ownerRouteRegistered && fiber.runtime.callback === McpClient.apply
      && stdio && route.transport === 'stdio'
      && route.command === stdio.command && route.cwd === stdio.cwd
      && Array.isArray(route.args) && route.args.length === stdio.args.length
      && route.args.every((argument, index) => argument === stdio.args[index])
      && route.env?.QDRANT_MEMORY_DSH_OWNER_TOKEN === stdio.env.QDRANT_MEMORY_DSH_OWNER_TOKEN) {
      ownerRouteRegistered = true
      allowedOwnerFibers.add(fiber)
      return
    }
    if (rejected.has(fiber)) return
    rejected.add(fiber)
    throw new Error('An Owner mode profile can have only one qdrant-memory MCP route')
  }, { global: true })
  return {
    beginOwnerRegistration() { ownerRegistrationOpen = true },
    endOwnerRegistration() { ownerRegistrationOpen = false },
  }
}

/** Select one storage target for the entire profile; never open a second writer. */
export async function apply(ctx, config) {
  const enabled = config.auto_capture.enabled || config.auto_recall.enabled || config.memory_injection.enabled
  if (config.mode === 'legacy') {
    if (enabled) throw new Error('Select native-owner or unified-owner explicitly before enabling automatic memory')
    await ctx.plugin(McpClient, {
      serverName: 'qdrant-memory', transport: 'stdio', command: 'npx',
      args: ['-y', '@cnkang/qdrant-memory-launcher@0.1.0-rc.18', 'mcp', 'dsh'],
    })
    return
  }
  if (!['native-owner', 'unified-owner'].includes(config.mode)) throw new Error('Unknown Qdrant Memory storage mode')
  if (legacyRouteRegistered(ctx)) {
    throw new Error('Remove the existing qdrant-memory MCP route before selecting an Owner mode')
  }
  const target = Native.runtimeTarget(process.env)
  const stdio = config.mode === 'unified-owner' ? Native.ownerMcpStdio(target) : undefined
  const routeGuard = guardLateLegacyRoute(ctx, stdio)
  if (config.mode === 'unified-owner') {
    routeGuard.beginOwnerRegistration()
    try {
      await ctx.plugin(McpClient, {
        serverName: 'qdrant-memory', transport: 'stdio', ...stdio,
        failOnStartupError: true,
      })
    } finally {
      routeGuard.endOwnerRegistration()
    }
  }
  await ctx.plugin(Native, config)
}
