"""Keep the opt-in SDK and HTTP transport out of the published installer."""

import tarfile
import tomllib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_modern_profile_is_private_and_dependency_only():
    profile = tomllib.loads(
        (ROOT / "tests/dev/modern/pyproject.toml").read_text(encoding="utf-8")
    )
    project = profile["project"]
    assert project["name"] == "qdrant-memory-mcp-profile-fixture"
    assert "Private :: Do Not Upload" in project["classifiers"]
    assert not project["dependencies"] and not project.get("scripts")
    assert profile["tool"]["setuptools"] == {"packages": [], "py-modules": []}
    assert project["optional-dependencies"]["modern"] == [
        "httpx2>=2.18.1,<3",
        "mcp>=2.3,<3",
    ]


def test_public_install_does_not_advertise_the_unreleased_profile():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))[
        "project"
    ]
    assert "modern" not in project["optional-dependencies"]
    assert project["scripts"] == {"qdrant-memory-mcp": "qdrant_memory.standalone:main"}
    assert "prune tests/dev" in (ROOT / "MANIFEST.in").read_text(encoding="utf-8")
    for archive in (ROOT / "dist").glob("*.tar.gz"):
        with tarfile.open(archive) as source:
            members = {name.partition("/")[2] for name in source.getnames()}
            assert not any(name.startswith("tests/dev/") for name in members)
            assert members.isdisjoint(
                {
                    "runtime-candidate.json",
                    "scripts/prepare_candidate_runtime.py",
                    "tests/test_candidate_runtime.py",
                }
            )
