"""Prevent regression to gRPC versions affected by GHSA-7cp4-9h55-9589."""

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def assert_fixed(version, source):
    """Require a release outside the advisory's affected gRPC branches."""
    parts = tuple(
        int(part) for part in re.match(r"(\d+)\.(\d+)\.(\d+)", version).groups()
    )
    major, minor, patch = parts
    if (major, minor) == (1, 84):
        fixed = patch >= 5
    elif (major, minor) == (1, 85):
        fixed = patch >= 5
    elif (major, minor) == (1, 86):
        fixed = patch >= 1
    else:
        # Older branches were not part of this advisory; retain only newer
        # releases here so these locks cannot silently return to an old branch.
        fixed = (major, minor) > (1, 86)
    assert fixed, f"{source}: grpcio {version} does not contain the required gRPC fix"


def test_dependency_locks_use_fixed_grpc():
    """Every checked dependency lock must pin a fixed gRPC release."""
    found = 0
    for pattern in (
        ".github/requirements-*-ci.txt",
        "runtime-locks/*.txt",
        "integrations/managed/requirements.lock",
    ):
        for path in sorted(ROOT.glob(pattern)):
            for version in re.findall(
                r"(?m)^grpcio==([^\s;\\]+)", path.read_text(encoding="utf-8")
            ):
                found += 1
                assert_fixed(version, path.relative_to(ROOT))
    assert found > 0

    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    versions = [
        package["version"] for package in lock["package"] if package["name"] == "grpcio"
    ]
    assert len(versions) == 1
    assert_fixed(versions[0], "uv.lock")
