"""Build the reviewed Runtime candidate wheel for development CI only."""

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

CANONICAL_REPOSITORY = "https://github.com/cnkang/hermes-plugin-qdrant-memory.git"
COMMIT_PATTERN = re.compile(r"[0-9a-f]{40}")
VERSION_PATTERN = re.compile(r"[0-9A-Za-z.!+_-]+")


def validate_source(source, event=None):
    """Bind the candidate lane to the canonical repository and a full commit."""
    if source.get("repository") != CANONICAL_REPOSITORY:
        raise ValueError(
            "Runtime candidate source must come from the canonical repository"
        )
    commit = source.get("commit")
    if not isinstance(commit, str) or COMMIT_PATTERN.fullmatch(commit) is None:
        raise ValueError(
            "Runtime candidate commit must be a full lowercase 40-character Git SHA"
        )
    version = source.get("version")
    if not isinstance(version, str) or VERSION_PATTERN.fullmatch(version) is None:
        raise ValueError("Runtime candidate version must be a valid pinned version")
    if (
        event if event is not None else os.environ.get("GITHUB_EVENT_NAME")
    ) == "pull_request":
        raise ValueError(
            "The Runtime candidate source build is disabled for pull requests"
        )


def main(root=None):
    """Clone the reviewed candidate commit and build its wheel beside the repo."""
    root = Path(root) if root is not None else Path(__file__).resolve().parents[1]
    source = json.loads((root / "runtime-candidate.json").read_text(encoding="utf-8"))
    validate_source(source)
    artifacts = root / ".candidate-runtime-dist"
    artifacts.mkdir(exist_ok=True)
    for stale in artifacts.glob("hermes_plugin_qdrant_memory-*.whl"):
        stale.unlink()
    # Fetch by object ID: rebasing the reviewed branch can remove the original
    # commit from a normal clone. Never substitute the tip of a moving branch.
    with tempfile.TemporaryDirectory(prefix="candidate-runtime-") as target:
        subprocess.run(["git", "init", "--quiet", target], check=True)
        subprocess.run(
            [
                "git",
                "-C",
                target,
                "fetch",
                "--depth=1",
                "--no-tags",
                source["repository"],
                source["commit"],
            ],
            check=True,
        )
        subprocess.run(
            ["git", "-C", target, "checkout", "--detach", source["commit"]],
            check=True,
        )
        subprocess.run(
            [
                sys.executable,
                "-m",
                "build",
                "--wheel",
                "--outdir",
                str(artifacts),
                target,
            ],
            check=True,
        )
    built = list(
        artifacts.glob(f"hermes_plugin_qdrant_memory-{source['version']}-*.whl")
    )
    if len(built) != 1:
        raise ValueError("Runtime candidate build did not produce the pinned version")
    print(
        f"Development-only Runtime candidate wheel from reviewed source {source['commit']}"
    )


if __name__ == "__main__":
    main()
