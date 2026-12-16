"""Explicit candidate-only acceptance; see modern/README.md for the isolated install."""

import hashlib
import importlib.metadata
import json
import os
import sys
from pathlib import Path

import pytest
from test_protocol import exercise_protocol_crud_restart
from test_protocol import (
    test_failed_write_recovers_through_mcp_after_restart as exercise_retry,
)
from test_protocol import test_stdout_is_jsonrpc_only as exercise_stdout


@pytest.fixture(scope="session", autouse=True)
def require_candidate():
    """Do not silently test the same-version release or an external uvx environment."""
    assert sys.prefix != sys.base_prefix
    assert not os.getenv("DIST_TEST_UVX") and not os.getenv(
        "DIST_TEST_UVX_RUNTIME_WHEELS"
    )
    importlib.metadata.distribution("qdrant-memory-mcp-profile-fixture")
    wheel = Path(os.environ["DIST_TEST_MODERN_RUNTIME_WHEEL"])
    runtime = importlib.metadata.distribution("hermes-plugin-qdrant-memory")
    origin = json.loads(runtime.read_text("direct_url.json") or "{}")
    assert origin.get("url", "").startswith("file:"), (
        "Install the candidate wheel directly"
    )
    with wheel.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    assert origin["archive_info"]["hashes"]["sha256"] == digest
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
