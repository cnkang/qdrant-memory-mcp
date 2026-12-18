"""Exercise isolated stdio from the exact hash-verified public Runtime wheel."""

import asyncio
import hashlib
import importlib.metadata
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from mcp import StdioServerParameters
from packaging.requirements import Requirement
from test_protocol import exercise_protocol_crud_restart
from test_protocol import (
    test_failed_write_recovers_through_mcp_after_restart as exercise_retry,
)
from test_protocol import test_stdout_is_jsonrpc_only as exercise_stdout


@pytest.fixture(scope="session", autouse=True)
def require_public_runtime():
    """Do not substitute a same-version source build or an external uvx environment."""
    assert sys.prefix != sys.base_prefix
    assert not os.getenv("DIST_TEST_UVX") and not os.getenv(
        "DIST_TEST_UVX_RUNTIME_WHEELS"
    )
    importlib.metadata.distribution("qdrant-memory-mcp-profile-fixture")
    source = json.loads((Path(__file__).resolve().parents[2] / "runtime-source.json").read_text(encoding="utf-8"))
    wheel = Path(os.environ["DIST_TEST_MODERN_RUNTIME_WHEEL"])
    runtime = importlib.metadata.distribution("hermes-plugin-qdrant-memory")
    assert runtime.version == source["version"]
    requirements = [Requirement(item) for item in runtime.requires]
    assert Requirement("httpx>=0.28,<1") in requirements
    assert Requirement('mcp>=1.30,<3; extra == "mcp"') in requirements
    assert not any(r.name == "httpx2" and r.marker is None for r in requirements)
    origin = json.loads(runtime.read_text("direct_url.json") or "{}")
    assert origin.get("url", "").startswith("file:"), (
        "Install the verified public wheel directly"
    )
    with wheel.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    assert origin["archive_info"]["hashes"]["sha256"] == digest == source["wheel_sha256"]
    assert "qdrant_memory/modern_mcp.py" in {str(path) for path in runtime.files or []}


@pytest.fixture
def modern(sandbox):
    """Swap only the stdio command; keep setup and foreign writes on the stable CLI."""
    profile, path, config, env, _, cli, embeddings = sandbox
    launch = [sys.executable, "-I", "-m", "qdrant_memory.modern_mcp"]
    return profile, path, config, env, launch, cli, embeddings


def test_modern_scoped_crud_restart(modern):
    exercise_protocol_crud_restart(modern)


def test_modern_stdout_protocol_only(modern):
    exercise_stdout(modern)


def test_modern_failed_write_and_operator_retry(modern):
    exercise_retry(modern)


@pytest.mark.parametrize(
    ("isolated", "client_prefix"),
    [(False, "python-httpx/"), (True, "python-httpx2/")],
    ids=("default-httpx", "isolated-httpx2"),
)
def test_sdk2_stdio_requests_identity_for_embeddings(
    sandbox, modern, isolated, client_prefix
):
    """Verify the library and encoding requested by each installed stdio entry point."""
    profile, _, _, env, script, _, embeddings = modern if isolated else sandbox
    args = [*script[1:], "--home", str(profile)]
    if not isolated:
        args.append("mcp")
    embeddings.request_headers.clear()

    async def check():
        """Discover tools and round-trip a memory through the modern SDK client."""
        from mcp import Client

        parameters = StdioServerParameters(
            command=script[0],
            args=args,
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

    assert embeddings.request_headers
    assert all(
        agent and agent.startswith(client_prefix) and encoding == "identity"
        for agent, encoding in embeddings.request_headers
    )


def test_missing_isolation_fails_before_touching_profile(tmp_path):
    """Unisolated launch reports an error without opening or creating a profile."""
    profile = tmp_path / "must-not-create"
    result = subprocess.run(
        [sys.executable, "-m", "qdrant_memory.modern_mcp", "--home", str(profile)],
        cwd=tmp_path, capture_output=True, text=True, timeout=15,
    )
    assert result.returncode == 2
    assert "dedicated virtual environment's Python and -I" in result.stderr
    assert not result.stdout and not profile.exists()
