import assert from "node:assert/strict";
import test from "node:test";
import { setImmediate } from "node:timers/promises";
import { createOwnerMemoryExtension } from "../integrations/pi/owner-memory.mjs";

// Ordered asynchronous steps: each promise waits for the previous one.
const runSequentially = (items, action) => items.reduce(
  (previous, item) => previous.then(() => action(item)), Promise.resolve());

function controlledOutbox(env) {
  const hooks = {}, entries = [], calls = [];
  let release, enter;
  const held = new Promise(resolve => { release = resolve; });
  const entered = new Promise(resolve => { enter = resolve; });
  const pi = { on(name, callback) { hooks[name] = callback; }, appendEntry(customType, data) { entries.push({ type: "custom", customType, data }); } };
  createOwnerMemoryExtension({ env, request: async (mode, value, configured) => {
    calls.push({ id: value.event_id, token: configured.QDRANT_MEMORY_REMOTE_TOKEN });
    if (calls.length === 1) enter();
    await held;
    return { status: "COMMITTED" };
  } })(pi);
  const ctx = { sessionManager: { getSessionId: () => "session", getEntries: () => entries }, hasUI: false };
  const turn = id => hooks.turn_end({ messageEntryId: id, message: { role: "assistant", content: [] } });
  return { hooks, entries, calls, release, entered, ctx, turn };
}

test("context packs whole Owner records including escaped text and provenance", async () => {
  const hooks = {};
  const rows = Array.from({ length: 5 }, (_, i) => ({ id: String(i), text: '"'.repeat(498) + "条件", version: "v1" }));
  const short = { id: "end", text: "仅限测试环境", version: "v2" };
  const memories = [{ text: "z".repeat(501) }, ...rows, short];
  createOwnerMemoryExtension({ env: { QDRANT_MEMORY_AUTO_RECALL: "1" }, request: async () => ({ memories }) })({
    on(name, handler) { hooks[name] = handler; }, appendEntry() {}
  });
  await hooks.before_agent_start({ prompt: "test constraints" }, { sessionManager: { getSessionId: () => "s" }, hasUI: false });
  const { messages } = await hooks.context({ messages: [] });
  const content = messages[0].content;
  assert.ok(content.length <= 4000);
  assert.deepEqual(JSON.parse(content.slice(content.indexOf("\n") + 1)), [...rows.slice(0, 3), short]);
});

test("inflight recall cannot cross a changed read credential", async () => {
  const hooks = {};
  const env = { QDRANT_MEMORY_AUTO_RECALL: "1", QDRANT_MEMORY_RECALL_TOKEN: "a".repeat(40) };
  let release;
  const response = new Promise(resolve => { release = resolve; });
  createOwnerMemoryExtension({ env, request: async () => response })({ on(name, handler) { hooks[name] = handler; }, appendEntry() {} });
  await hooks.before_agent_start({ prompt: "original authorized project" }, { sessionManager: { getSessionId: () => "s" }, hasUI: false });
  const pending = hooks.context({ messages: [] });
  env.QDRANT_MEMORY_RECALL_TOKEN = "b".repeat(40);
  release({ memories: [{ text: "old project private result", version: "v1" }] });
  assert.deepEqual((await pending).messages, []);
});

test("a quarantined event is a terminal acknowledgement, not a retry loop", async () => {
  const hooks = {}, entries = [];
  let sends = 0;
  const pi = { on(name, callback) { hooks[name] = callback; }, appendEntry(customType, data) { entries.push({ type: "custom", customType, data }); } };
  createOwnerMemoryExtension({ env: { QDRANT_MEMORY_AUTO_CAPTURE: "1" }, request: async () => { sends++; return { status: "QUARANTINED" }; } })(pi);
  const ctx = { sessionManager: { getSessionId: () => "session", getEntries: () => entries }, hasUI: false };
  await hooks.session_start({}, ctx);
  await hooks.before_agent_start({ prompt: "synthetic permitted fact" }, ctx);
  await hooks.turn_end({ messageEntryId: "one", message: { role: "assistant", content: [] } });
  await hooks.session_shutdown();
  assert.equal(entries.at(-1).customType, "qdrant-owner-ack");
  assert.equal(entries.at(-1).data.status, "QUARANTINED");
  assert.equal(sends, 1);
});

test("pending delivery cannot block a prompt or duplicate sends during concurrent hooks", async () => {
  const h = controlledOutbox({ QDRANT_MEMORY_AUTO_CAPTURE: "1", QDRANT_MEMORY_REMOTE_TOKEN: "a".repeat(40) });
  await h.hooks.before_agent_start({ prompt: "first fact" }, h.ctx);
  const first = h.turn("one");
  await h.entered;
  let delivered = false;
  const prompt = h.hooks.before_agent_start({ prompt: "second fact" }, h.ctx).then(() => { delivered = true; });
  try {
    await setImmediate();
    assert.equal(delivered, true, "new prompt must not await the held outbox request");
    const second = h.turn("two");
    h.release();
    await Promise.all([first, second, prompt]);
    assert.deepEqual(h.calls.map(row => row.id), ["session:one", "session:two"]);
    assert.equal(h.entries.filter(row => row.customType === "qdrant-owner-ack").length, 2);
  } finally { h.release(); await Promise.allSettled([first, prompt]); }
});

test("a binding change during a drain cannot send old raw events using a new credential", async () => {
  const env = { QDRANT_MEMORY_AUTO_CAPTURE: "1", QDRANT_MEMORY_REMOTE_TOKEN: "a".repeat(40) };
  const h = controlledOutbox(env);
  await h.hooks.before_agent_start({ prompt: "old private fact" }, h.ctx);
  const first = h.turn("one");
  await h.entered;
  const oldPending = h.turn("two");
  env.QDRANT_MEMORY_REMOTE_TOKEN = "b".repeat(40);
  const next = h.hooks.before_agent_start({ prompt: "new authorized fact" }, h.ctx);
  const current = h.turn("three");
  h.release();
  await Promise.all([first, oldPending, next, current]);
  assert.deepEqual(h.calls, [
    { id: "session:one", token: "a".repeat(40) },
    { id: "session:three", token: "b".repeat(40) }
  ]);
  assert.deepEqual(h.entries.filter(row => row.customType === "qdrant-owner-ack").map(row => row.data.event_id), ["session:three"]);
  const statuses = () => h.entries.filter(row => row.customType === "qdrant-owner-status");
  assert.equal(statuses().length, 1);
  assert.equal(statuses()[0].data.retained_events, 2);
  await runSequentially(Array.from({ length: 20 }, (_, index) => index), async index => {
    await h.hooks.before_agent_start({ prompt: `new authorized prompt ${index}` }, h.ctx);
  });
  assert.equal(statuses().length, 1, "unchanged stale events must not grow the session per prompt");
  await h.hooks.session_start({}, h.ctx);
  await h.hooks.before_agent_start({ prompt: "resumed authorized prompt" }, h.ctx);
  assert.equal(statuses().length, 2, "a resumed session reports its retained events once");
  env.QDRANT_MEMORY_REMOTE_TOKEN = "a".repeat(40);
  await h.hooks.before_agent_start({ prompt: "original binding restored" }, h.ctx);
  await h.hooks.session_shutdown();
  env.QDRANT_MEMORY_REMOTE_TOKEN = "b".repeat(40);
  await h.hooks.before_agent_start({ prompt: "no stale events remain" }, h.ctx);
  assert.equal(statuses().length, 2);
  assert.deepEqual(h.calls.slice(2), [
    { id: "session:one", token: "a".repeat(40) },
    { id: "session:two", token: "a".repeat(40) }
  ]);
});

test("default off does not register lifecycle capture", () => {
  createOwnerMemoryExtension({ env: {} })({ on() { assert.fail("Unexpected hook"); } });
});

test("Owner cancellation is terminal and is never reported as committed", async () => {
  const hooks = {}, entries = [];
  let sends = 0;
  const pi = { on(name, callback) { hooks[name] = callback; }, appendEntry(customType, data) { entries.push({ type: "custom", customType, data }); } };
  createOwnerMemoryExtension({ env: { QDRANT_MEMORY_AUTO_CAPTURE: "1" }, request: async () => { sends++; return { status: "CANCELLED" }; } })(pi);
  const ctx = { sessionManager: { getSessionId: () => "session", getEntries: () => entries }, hasUI: false };
  await hooks.session_start({}, ctx);
  await hooks.before_agent_start({ prompt: "synthetic permitted fact" }, ctx);
  await hooks.turn_end({ messageEntryId: "one", message: { role: "assistant", content: [] } });
  assert.equal(entries.at(-1).customType, "qdrant-owner-ack");
  assert.equal(entries.at(-1).data.status, "CANCELLED");
  await hooks.session_start({}, ctx);
  await hooks.session_shutdown();
  assert.equal(sends, 1);
});

test("official hook shapes retain failed events, retry IDs and fresh recall", async () => {
  const hooks = {}, entries = [], calls = [];
  let available = false;
  const pi = { on(name, callback) { hooks[name] = callback; }, appendEntry(customType, data) { entries.push({ type: "custom", customType, data }); } };
  const request = async (mode, value) => {
    calls.push({ mode, value });
    if (!available) throw new Error("synthetic outage");
    return mode === "remote-event" ? { status: "COMMITTED" } : { memories: [{ text: "SQLite WAL", version: "v1" }] };
  };
  createOwnerMemoryExtension({ env: { QDRANT_MEMORY_AUTO_CAPTURE: "1", QDRANT_MEMORY_AUTO_RECALL: "1" }, request })(pi);
  const ctx = { sessionManager: { getSessionId: () => "session", getEntries: () => entries }, hasUI: false };
  await hooks.session_start({}, ctx);
  await hooks.before_agent_start({ prompt: "Project Alpha uses SQLite WAL." }, ctx);
  await hooks.turn_end({ messageEntryId: "turn1", message: { role: "assistant", content: [{ type: "text", text: "ack" }] } });
  assert.equal(entries.filter(e => e.customType === "qdrant-owner-event").length, 1);
  available = true;
  await hooks.session_start({}, ctx);
  assert.equal(entries.at(-1).customType, "qdrant-owner-ack");
  const sends = calls.filter(c => c.mode === "remote-event");
  assert.equal(sends[0].value.event_id, sends[1].value.event_id);
  assert.equal(await hooks.before_agent_start({ prompt: "journal mode?" }, ctx), undefined);
  const result = await hooks.context({ messages: [{ role: "user", content: "question" }] }, ctx);
  assert.match(result.messages.at(-1).content, /SQLite WAL/);
  available = false;
  const denied = await hooks.context({ messages: result.messages }, ctx);
  assert.equal(denied.messages.length, 1);
});

test("pending events cannot be replayed after a credential or Owner binding change", async () => {
  const hooks = {}, entries = [], sends = [];
  const env = { QDRANT_MEMORY_AUTO_CAPTURE: "1", QDRANT_MEMORY_OWNER_URL: "https://owner.test/mcp", QDRANT_MEMORY_REMOTE_TOKEN: "a".repeat(40) };
  let online = false;
  const pi = { on(name, callback) { hooks[name] = callback; }, appendEntry(customType, data) { entries.push({ type: "custom", customType, data }); } };
  createOwnerMemoryExtension({ env, request: async (mode, value) => {
    sends.push(value);
    if (online) {
      return { status: "COMMITTED" };
    }
    throw new Error("offline");
  } })(pi);
  const ctx = { sessionManager: { getSessionId: () => "session", getEntries: () => entries }, hasUI: false };
  await hooks.session_start({}, ctx);
  await hooks.before_agent_start({ prompt: "private original project" }, ctx);
  await hooks.turn_end({ messageEntryId: "turn1", message: { role: "assistant", content: [] } });
  env.QDRANT_MEMORY_REMOTE_TOKEN = "b".repeat(40);
  await hooks.before_agent_start({ prompt: "new project" }, ctx);
  assert.equal(sends.length, 1);
  online = true;
  await hooks.turn_end({ messageEntryId: "turn2", message: { role: "assistant", content: [] } });
  assert.equal(sends.length, 2);
  assert.equal(sends[1].user, "new project");
});

test("ephemeral recall omits an oversized fact and its provenance together", async () => {
  const hooks = {};
  const pi = { on(name, callback) { hooks[name] = callback; }, appendEntry() {} };
  createOwnerMemoryExtension({ env: { QDRANT_MEMORY_AUTO_RECALL: "1" }, request: async () => ({ memories: [
    { text: "x".repeat(10000), space_id: "alpha", version: "v1", created_by: "hermes-a", id: "one" }
  ] }) })(pi);
  await hooks.before_agent_start({ prompt: "Alpha?" }, { sessionManager: { getSessionId: () => "s" }, hasUI: false });
  const result = await hooks.context({ messages: [] });
  assert.deepEqual(result.messages, []);
});

test("private capture and project recall use independently scoped credentials", async () => {
  const hooks = {}, calls = [];
  const env = { QDRANT_MEMORY_AUTO_CAPTURE: "1", QDRANT_MEMORY_AUTO_RECALL: "1",
    QDRANT_MEMORY_REMOTE_TOKEN: "private-device-token", QDRANT_MEMORY_RECALL_TOKEN: "project-read-token" };
  const pi = { on(name, callback) { hooks[name] = callback; }, appendEntry() {} };
  createOwnerMemoryExtension({ env, request: async (mode, value, configured) => {
    calls.push({ mode, token: configured.QDRANT_MEMORY_REMOTE_TOKEN });
    return mode === "remote-call" ? { memories: [] } : { status: "COMMITTED" };
  } })(pi);
  await hooks.before_agent_start({ prompt: "Project Alpha?" }, { sessionManager: { getSessionId: () => "s" }, hasUI: false });
  await hooks.context({ messages: [] });
  await hooks.turn_end({ messageEntryId: "one", message: { role: "assistant", content: [] } });
  assert.equal(calls.find(call => call.mode === "remote-call").token, "project-read-token");
  assert.equal(calls.find(call => call.mode === "remote-event").token, "private-device-token");
});
