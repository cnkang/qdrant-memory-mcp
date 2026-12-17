"""Verify transparent warm behavior through the actual Node readiness boundary."""

import asyncio
import importlib.metadata
import json
import shutil
import time
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from test_protocol import test_stdout_is_jsonrpc_only as exercise_stdout


ROOT = Path(__file__).resolve().parents[1]


def test_bridge_catalogue_is_exact_runtime_schema():
    """Compare the managed catalogue to its own hash-locked Runtime."""
    from qdrant_memory.tools import schemas

    folder = ROOT / "integrations/managed"
    version = json.loads((folder / "runtime.json").read_text(encoding="utf-8"))["version"]
    assert importlib.metadata.version("hermes-plugin-qdrant-memory") == version
    expected = [dict(name=t["name"], description=t["description"], inputSchema=t["parameters"])
                for t in schemas()]
    assert json.loads((folder / "tools.json").read_text(encoding="utf-8")) == expected


def is_error(result):
    """Read the tool error flag across MCP SDK 1.x (isError) and 2.x (is_error)."""
    return getattr(result, "is_error", getattr(result, "isError", None))


def managed(sandbox):
    profile, path, config, env, launch, cli, embeddings = sandbox
    node = shutil.which("node")
    assert node, "Managed bridge acceptance requires Node.js 20+"
    env["QDRANT_TEST_BACKEND"] = json.dumps(
        {
            "command": launch[0],
            "args": [*launch[1:], "--home", str(profile), "mcp"],
            "env": env.copy(),
        }
    )
    return (
        profile,
        path,
        config,
        env,
        [node, str(Path(__file__).with_name("managed-backend.mjs"))],
        cli,
        embeddings,
    )


def test_bridge_crud_restart_scope_writerlease_and_redaction(sandbox):
    profile, _, _, env, launch, cli, _ = managed(sandbox)

    async def phase(callback):
        params = StdioServerParameters(command=launch[0], args=launch[1:], env=env)
        async with stdio_client(params) as streams:
            async with ClientSession(*streams) as session:
                await asyncio.wait_for(session.initialize(), 5)
                assert len((await session.list_tools()).tools) == 4
                # Windows CI can take over 10 seconds to import the installed
                # Runtime. Use the same bounded startup budget as the direct
                # stdio test. Poll only reads; never retry or queue a write.
                deadline = time.monotonic() + 90
                while time.monotonic() < deadline:
                    result = await asyncio.wait_for(
                        session.call_tool(
                            "qdrant_memory_search", {"query": "readiness"}
                        ),
                        timeout=max(0.001, deadline - time.monotonic()),
                    )
                    if not is_error(result):
                        break
                    assert "Preparing" in result.content[0].text
                    await asyncio.sleep(0.1)
                else:
                    raise AssertionError("Runtime did not become ready")
                return await callback(session)

    async def call(session, name, arguments, ok=True):
        result = await session.call_tool("qdrant_memory_" + name, arguments)
        assert bool(is_error(result)) is not ok
        return json.loads(result.content[0].text)

    async def first(session):
        added = await call(session, "add", {"text": "managed synthetic preference"})
        memory_id = added["id"]
        await call(
            session, "update", {"id": memory_id, "text": "managed updated preference"}
        )
        await call(session, "add", {"text": "denied", "user_id": "other"}, ok=False)
        assert (
            cli("add", "--text", "busy", ok=False)["error"]["type"] == "WriterBusyError"
        )
        return memory_id

    memory_id = asyncio.run(phase(first))

    async def second(session):
        found = await call(session, "search", {"query": "managed updated preference"})
        assert any(
            m["id"] == memory_id and m["text"] == "managed updated preference"
            for m in found["memories"]
        )
        await call(session, "delete", {"id": memory_id})

    asyncio.run(phase(second))

    async def third(session):
        found = await call(session, "search", {"query": "managed updated preference"})
        assert not found["memories"]

    asyncio.run(phase(third))
    assert cli("doctor")["ok"] is True


def test_bridge_stdout_protocol_only(sandbox):
    exercise_stdout(managed(sandbox))
