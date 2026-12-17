"""Guard the boundary between end-user MCP artifacts and test-only harnesses."""

import json
import tarfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_manifest_excludes_test_only_harness_artifacts():
    """Exclude test-only harness files from the published source archive."""
    manifest = (ROOT / "MANIFEST.in").read_text(encoding="utf-8")
    # Test/acceptance harness lockfiles must not ship to end users.
    assert "integrations/agent-hosts/package" not in manifest
    # Broad DSH include would pull in the contract-test package.json/lock.
    assert "recursive-include integrations/dsh *.yml *.md *.json" not in manifest
    # Node-only acceptance tests are not part of the Python sdist.
    assert "recursive-include tests *.mjs" not in manifest
    assert "tests/test_managed_bootstrap.mjs" not in manifest
    # Development-only security audits stay out of the sdist.
    assert "prune tests/dev" in manifest
    assert "prune tests/cross_client_e2e" in manifest
    assert "exclude integrations/dsh/bundle/package-lock.json" in manifest
    # The opt-in DSH acceptance harness needs files the sdist does not carry.
    assert "exclude tests/dsh_acceptance.py" in manifest
    # The existing-host handoff harness needs an external Runtime checkout.
    assert "exclude tests/test_native_pi_handoff.py" in manifest
    # The managed bridge test needs the Node fixture the sdist does not carry.
    assert "exclude tests/managed_acceptance.py" in manifest
    assert "recursive-include tests *.py" in manifest


def test_pyproject_declares_dev_dependencies_separately():
    """Keep development tools out of the published runtime dependencies."""
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    project = metadata["project"]
    # Test-only dependencies live in the optional dev group, not in runtime.
    dev = project["optional-dependencies"]["dev"]
    assert any(requirement.startswith("pytest") for requirement in dev)
    # Runtime dependency stays minimal and exact.
    runtime = json.loads((ROOT / "runtime-source.json").read_text(encoding="utf-8"))
    assert project["dependencies"] == [f"hermes-plugin-qdrant-memory[mcp]=={runtime['version']}"]


def test_dev_security_audits_live_outside_shipped_tests():
    """Keep development security audits out of published test artifacts."""
    sdists = list((ROOT / "dist").glob("*.tar.gz"))
    if sdists:
        with tarfile.open(sdists[0]) as archive:
            names = [name.split("/", 1)[-1] for name in archive.getnames()]
        assert not any(
            name.endswith("tests/dev/test_dsh_lock_audit.py") for name in names
        )
        assert not any(name.startswith('tests/cross_client_e2e/') for name in names)
        assert not any(
            name.endswith(
                (
                    "tests/dsh_acceptance.py",
                    "tests/managed_acceptance.py",
                    "tests/test_native_pi_handoff.py",
                )
            )
            for name in names
        )
        assert not any(
            name.startswith("integrations/agent-hosts/") for name in names
        )
        assert "integrations/dsh/package.json" not in names
        # Harness lockfiles stay out; integrations/managed/requirements.lock ships.
        assert not any(name.endswith("package-lock.json") for name in names)
        assert not any(
            name.startswith("tests/") and name.endswith(".mjs") for name in names
        )
    else:
        # Without a built artifact, enforce the same boundary through the manifest.
        manifest = (ROOT / "MANIFEST.in").read_text(encoding="utf-8")
        assert "prune tests/dev" in manifest
        assert "exclude tests/dsh_acceptance.py" in manifest
        assert "exclude tests/test_native_pi_handoff.py" in manifest
        assert "exclude tests/managed_acceptance.py" in manifest
        assert "integrations/agent-hosts/package" not in manifest
        assert "recursive-include integrations/dsh *.yml *.md *.json" not in manifest
        assert "recursive-include tests *.mjs" not in manifest
