"""Exercise installed console scripts over stdio using only disposable services."""

import asyncio
import importlib.metadata
import json
import queue
import re
import subprocess
import threading
import tomllib
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def _uvx_package_requirement():
    """Pin uvx acceptance to the MCP distribution under test."""
    return f"qdrant-memory-mcp=={importlib.metadata.version('qdrant-memory-mcp')}"


def _copilot_configuration():
    """Validate the native Copilot example against this distribution's manifest."""
    root = Path(__file__).resolve().parents[1]
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))[
        "project"
    ]
    manifest = json.loads((root / "server.json").read_text(encoding="utf-8"))
    package = manifest["packages"][0]
    version = project["version"]
    runtime_requirement = next(
        dependency
        for dependency in project["dependencies"]
        if dependency.startswith("hermes-plugin-qdrant-memory")
    )
    runtime_version = runtime_requirement.rsplit("==", 1)[1]
    assert project["name"] == package["identifier"] == "qdrant-memory-mcp"
    assert manifest["version"] == package["version"] == version
    assert importlib.metadata.version("qdrant-memory-mcp") == version
    assert package["runtimeHint"] == "uvx"
    assert package["transport"]["type"] == "stdio"
    assert runtime_requirement in (
        importlib.metadata.distribution("qdrant-memory-mcp").requires or []
    )
    assert importlib.metadata.version("hermes-plugin-qdrant-memory") == runtime_version
    assert [
        (argument["type"], argument.get("name", argument.get("value")))
        for argument in package["packageArguments"]
    ] == [("named", "--home"), ("positional", "mcp")]

    quickstart = (root / "docs/quickstart.md").read_text(encoding="utf-8")
    assert f"pins Runtime {runtime_version}" in quickstart
    section = quickstart.split("### VS Code Copilot", 1)[1].split("\n### ", 1)[0]
    example = re.search(r"```json\s*(.*?)\s*```", section, flags=re.DOTALL)
    assert example, "VS Code Copilot quickstart must include its native JSON example"
    entry = json.loads(example.group(1))["mcpServers"]["qdrant-memory"]
    assert entry["type"] == "stdio"
    assert entry["command"] == package["runtimeHint"]
    assert entry["args"] == [
        "--from",
        f"{package['identifier']}=={package['version']}",
        package["identifier"],
        "--home",
        "/path/to/copilot-profile",
        "mcp",
    ]
    return entry["args"][3:]


def test_uvx_acceptance_tracks_installed_distribution(monkeypatch):
    monkeypatch.setattr(importlib.metadata, "version", lambda _name: "9.8.7")
    assert _uvx_package_requirement() == "qdrant-memory-mcp==9.8.7"


def test_copilot_configuration_and_protocol_crud_restart(sandbox):
    """Check Copilot config parity and candidate/public SDK CRUD over stdio."""
    app_args = _copilot_configuration()
    exercise_protocol_crud_restart(sandbox, app_args)


def exercise_protocol_crud_restart(sandbox, app_args=None):
    """Exercise stdio SDK CRUD, scopes and restart persistence in a sandbox."""
    profile, config_path, config, env, script, cli, _ = sandbox
    if app_args is None:
        app_args = ["--home", str(profile), "mcp"]
    else:
        app_args = list(app_args)
    app_args[app_args.index("--home") + 1] = str(profile)
    foreign = []
    for user, agent in [("other-user", "test-agent"), ("test-user", "other-agent")]:
        config["scope"] = {"user_id": user, "agent_id": agent}
        config_path.write_text(json.dumps(config), encoding="utf-8")
        foreign.append(cli("add", "--text", f"private-{user}-{agent}")["id"])
    config["scope"] = {"user_id": "test-user", "agent_id": "test-agent"}
    config_path.write_text(json.dumps(config), encoding="utf-8")

    async def connection(callback):
        """Open a real stdio SDK session and execute one acceptance phase."""
        parameters = StdioServerParameters(
            command=script[0],
            args=[*script[1:], *app_args],
            env=env,
            cwd=str(profile.parent),
        )
        async with stdio_client(parameters) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                return await callback(session)

    async def call(session, tool, arguments, ok=True):
        """Decode a scoped tool result and reject sensitive data in errors."""
        result = await session.call_tool("qdrant_memory_" + tool, arguments)
        assert result.model_dump(by_alias=True)["isError"] is not ok
        encoded = result.content[0].text
        if not ok:
            assert all(
                secret not in encoded
                for secret in [
                    "sensitive-fixture-value",
                    "Traceback",
                    "private-other-user",
                    "private-test-user-other-agent",
                ]
            )
        return json.loads(encoded)

    async def first(session):
        """Check tool schemas, CRUD authorization and competing writer refusal."""
        tools = (await session.list_tools()).tools
        assert {t.name for t in tools} == {
            "qdrant_memory_search",
            "qdrant_memory_add",
            "qdrant_memory_update",
            "qdrant_memory_delete",
        }
        assert all(
            t.model_dump(by_alias=True)["inputSchema"]["additionalProperties"] is False
            for t in tools
        )
        added = await call(session, "add", {"text": "distribution durable fact"})
        memory_id = added["id"]
        found = await call(session, "search", {"query": "distribution durable fact"})
        assert memory_id in {m["id"] for m in found["memories"]}
        assert not set(foreign) & {m["id"] for m in found["memories"]}
        # A topic in the query is not an exact stored metadata category.
        filtered = await call(
            session, "search", {"query": "distribution durable fact", "category": "distribution"}
        )
        assert memory_id not in {m["id"] for m in filtered["memories"]}
        await call(session, "update", {"id": memory_id, "text": "updated durable fact"})
        for memory in foreign:
            await call(
                session,
                "update",
                {"id": memory, "text": "sensitive-fixture-value"},
                ok=False,
            )
            await call(session, "delete", {"id": memory}, ok=False)
        await call(
            session,
            "add",
            {"text": "sensitive-fixture-value", "user_id": "other-user"},
            ok=False,
        )
        await call(
            session, "add", {"text": {"api_key": "sensitive-fixture-value"}}, ok=False
        )
        busy = cli("add", "--text", "busy", ok=False)
        assert busy["error"]["type"] == "WriterBusyError"
        return memory_id

    memory_id = asyncio.run(connection(first))

    async def restarted(session):
        """Verify the replacement survives restart before deleting its exact ID."""
        found = await call(session, "search", {"query": "updated durable fact"})
        matches = [m for m in found["memories"] if m["id"] == memory_id]
        assert len(matches) == 1
        assert matches[0]["text"] == "updated durable fact"
        await call(session, "delete", {"id": memory_id})

    asyncio.run(connection(restarted))

    async def deleted(session):
        """Verify a deleted memory remains absent on a subsequent server restart."""
        found = await call(session, "search", {"query": "updated durable fact"})
        assert not found["memories"]

    asyncio.run(connection(deleted))


def test_similar_explicit_facts_survive_sdk_calls_and_restart(sandbox):
    """Retain distinct cosine-identical facts and deduplicate exact text across restart."""
    profile, _, _, env, script, cli, _ = sandbox

    async def check():
        """Save both similar facts through the SDK and verify canonical duplicate handling."""
        params = StdioServerParameters(
            command=script[0],
            args=[*script[1:], "--home", str(profile), "mcp"],
            env=env,
        )
        async with stdio_client(params) as streams:
            async with ClientSession(*streams) as session:
                await session.initialize()
                ids = []
                for text in (
                    "similarity-fixture: cats preferred",
                    "similarity-fixture: cats avoided",
                ):
                    result = await session.call_tool(
                        "qdrant_memory_add", {"text": text}
                    )
                    assert not result.model_dump(by_alias=True)["isError"], (
                        result.content
                    )
                    value = json.loads(result.content[0].text)
                    assert value["action"] == "ADD"
                    ids.append(value["id"])
                result = await session.call_tool(
                    "qdrant_memory_add", {"text": "similarity-fixture: cats preferred"}
                )
                assert json.loads(result.content[0].text) == {
                    "action": "SKIP",
                    "id": ids[0],
                }
                assert len(set(ids)) == 2
                return set(ids)

    ids = asyncio.run(check())
    assert {
        m["id"]
        for m in cli("search", "--query", "similarity-fixture: cats")["memories"]
    } == ids


def test_stdout_is_jsonrpc_only(sandbox):
    """Require stdout to contain only the expected JSON-RPC responses."""
    profile, _, _, env, script, _, _ = sandbox
    messages = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {"name": "distribution-test", "version": "1"},
            },
        },
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    ]
    process = subprocess.Popen(
        [*script, "--home", str(profile), "mcp"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
        cwd=profile.parent,
    )
    received = queue.Queue()

    def read_stdout():
        """Collect server protocol lines without blocking the parent test."""
        for line in process.stdout:
            received.put(line)

    reader = threading.Thread(target=read_stdout, daemon=True)
    reader.start()
    try:
        process.stdin.write(json.dumps(messages[0]) + "\n")
        process.stdin.flush()
        initialized = json.loads(received.get(timeout=90))
        assert initialized["id"] == 1
        assert initialized["jsonrpc"] == "2.0"
        assert "result" in initialized
        process.stdin.write("".join(json.dumps(m) + "\n" for m in messages[1:]))
        process.stdin.flush()
        listed = json.loads(received.get(timeout=30))
        assert listed["id"] == 2
        assert listed["jsonrpc"] == "2.0"
        assert "result" in listed
        assert len(listed["result"]["tools"]) == 4
    finally:
        process.stdin.close()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
        reader.join(timeout=5)
    assert process.returncode == 0, process.stderr.read()
    assert not reader.is_alive()
    assert received.empty(), "Unexpected stdout after protocol responses"
    process.stdout.close()
    process.stderr.close()


def test_failed_write_recovers_through_mcp_after_restart(sandbox):
    """Recover a terminal failed write through the supported operator retry flow."""
    profile, _, _, env, script, cli, embeddings = sandbox

    async def run(failing):
        """Inject a tool write failure or verify its durable recovery after restart."""
        parameters = StdioServerParameters(
            command=script[0],
            args=[*script[1:], "--home", str(profile), "mcp"],
            env=env,
        )
        async with stdio_client(parameters) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                if failing:
                    embeddings.failures = 10
                    result = await session.call_tool(
                        "qdrant_memory_add", {"text": "recover-fixture durable fact"}
                    )
                    assert result.model_dump(by_alias=True)["isError"]
                else:
                    found = await session.call_tool(
                        "qdrant_memory_search",
                        {"query": "recover-fixture durable fact"},
                    )
                    assert not found.model_dump(by_alias=True)["isError"]
                    memories = json.loads(found.content[0].text)["memories"]
                    assert len(memories) == 1
                    assert memories[0]["text"] == "recover-fixture durable fact"

    asyncio.run(run(True))
    embeddings.failures = 0
    # Terminal FAILED operations use the existing trusted operator retry flow.
    # Never rewrite ledger rows or invoke private Runtime methods in acceptance.
    cli("retry")
    asyncio.run(run(False))


def test_modern_sdk2_protocol_over_stdio(sandbox):
    """Exercise the modern 2026-07-28 protocol path through the installed launcher."""
    profile, _, _, env, script, _, _ = sandbox

    async def check():
        """Discover tools and round-trip a memory through the modern SDK client."""
        from mcp import Client

        parameters = StdioServerParameters(
            command=script[0],
            args=[*script[1:], "--home", str(profile), "mcp"],
            env=env,
            cwd=str(profile.parent),
        )
        async with Client(parameters, mode="2026-07-28") as client:
            assert client.protocol_version == "2026-07-28"
            tools = await client.list_tools()
            assert {tool.name for tool in tools.tools} == {
                "qdrant_memory_search",
                "qdrant_memory_add",
                "qdrant_memory_update",
                "qdrant_memory_delete",
            }
            added = await client.call_tool(
                "qdrant_memory_add", {"text": "modern protocol distribution fact"}
            )
            assert added.model_dump(by_alias=True)["isError"] is False
            memory_id = json.loads(added.content[0].text)["id"]
            found = await client.call_tool(
                "qdrant_memory_search", {"query": "modern protocol distribution fact"}
            )
            assert found.model_dump(by_alias=True)["isError"] is False
            assert memory_id in {
                row["id"] for row in json.loads(found.content[0].text)["memories"]
            }

    asyncio.run(check())
