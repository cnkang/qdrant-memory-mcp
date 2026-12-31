#!/usr/bin/env python3
"""Classify whether a change needs native platform qualification.

Pull-request workflows evaluate this policy from the trusted base commit so a
contributor cannot change the policy and skip native checks in the same pull
request. The policy fails closed when the changed-file set cannot be computed.
"""

from __future__ import annotations

import argparse
import fnmatch
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

PROFILES: dict[str, dict[str, Any]] = {
    "mcp": {
        "mode": "conservative",
        "native": (
            "pyproject.toml",
            "requirements*.txt",
            "package.json",
            "package-lock.json",
            "runtime.json",
            "runtime-candidate.json",
            ".github/scripts/**",
            ".github/actions/**",
            ".github/workflows/ci.yml",
            ".github/workflows/cross-harness.yml",
            ".github/workflows/codex-plugin.yml",
            ".github/workflows/managed-bootstrap.yml",
            ".github/workflows/dsh-native.yml",
            ".github/workflows/launcher-candidate.yml",
            "scripts/**",
            "npm/**",
            "integrations/**",
            "tools.json",
            "tests/test_ci_*.py",
            "tests/test_distribution.py",
            "tests/test_release*.py",
            "tests/test_runtime_source.py",
            "tests/test_candidate_runtime.py",
            "tests/test_package_boundaries.py",
            "tests/test_managed*.py",
            "tests/test_managed*.mjs",
            "tests/test_codex*.py",
            "tests/test_cross_harness.py",
            "tests/test_dsh*.py",
            "tests/test_dsh*.mjs",
            "tests/test_workbuddy*.py",
            "tests/test_public_launcher*.mjs",
            "tests/test_launcher_package.py",
            "tests/test_pack_scripts.py",
            "tests/test_protocol.py",
            "tests/dsh_acceptance.py",
            "tests/dsh_native_e2e/**",
            "tests/cross_client_e2e/**",
        ),
        "safe": (
            "*.md",
            "docs/**",
            ".delivery/**",
            ".github/CODEOWNERS",
            ".github/dependabot.yml",
            ".github/ISSUE_TEMPLATE/**",
            ".github/PULL_REQUEST_TEMPLATE*",
            ".github/workflows/codeql.yml",
            ".github/workflows/dependency-review.yml",
            "tests/**",
        ),
    },
}


def _matches(path: str, patterns: tuple[str, ...]) -> bool:
    return any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns)


def _normalize(path: str) -> str:
    path = path.replace("\\", "/")
    while path.startswith("./"):
        path = path[2:]
    return path


def classify(profile: str, files: list[str]) -> bool:
    """Return True when changed files require native platform qualification."""
    if profile not in PROFILES:
        raise ValueError(f"unknown platform scope profile: {profile}")
    normalized = [_normalize(path) for path in files if path]
    if not normalized:
        return True
    config = PROFILES[profile]
    if any(_matches(path, config["native"]) for path in normalized):
        return True
    return not all(_matches(path, config["safe"]) for path in normalized)


def _canonical_object_id(value: str) -> str:
    if re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", value) is None:
        raise ValueError("base and head must be full lowercase Git object IDs")
    # Re-encode a number rather than forwarding any part of the original argument.
    return format(int(value, 16), "040x" if len(value) == 40 else "064x")


def _git_files(repo: Path, base: str, head: str) -> list[str]:
    base_id = _canonical_object_id(base)
    head_id = _canonical_object_id(head)
    result = subprocess.run(
        ["git", "diff", "--name-only", "--no-renames", f"{base_id}...{head_id}", "--"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True, choices=sorted(PROFILES))
    parser.add_argument("--repo", default=".")
    parser.add_argument("--base")
    parser.add_argument("--head")
    parser.add_argument("--files", nargs="*")
    args = parser.parse_args(argv)
    try:
        if args.files is not None:
            files = list(args.files)
        else:
            if not args.base or not args.head:
                raise ValueError("both --base and --head are required")
            files = _git_files(Path(args.repo), args.base, args.head)
        needed = classify(args.profile, files)
    except Exception as exc:  # noqa: BLE001 - fail closed on policy errors
        print(f"platform scope classification failed: {exc}", file=sys.stderr)
        needed = True
    print("true" if needed else "false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
