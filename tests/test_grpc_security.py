"""Prevent regression to gRPC versions affected by GHSA-7cp4-9h55-9589."""

import hashlib
import json
import re
import shutil
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

# The immutable published launcher retains affected dependencies until a
# maintainer approves a new launcher release. See docs/dependency-security-development.md.
PUBLISHED_MANAGED_LOCK = Path("integrations/managed/requirements.lock")
PUBLISHED_LAUNCHER_VERSION = "0.1.0-rc.16"
PUBLISHED_MANAGED_LOCK_SHA256 = (
    "f13e895f75d14913e0670f9f978ce8d81c503b5f630b903cc1e37615da9793ca"
)


def is_published_managed_exception(relative, package, version):
    """Allow only the exact affected versions in the unchanged published launcher."""
    expected = {"grpcio": "1.84.0", "httpx2": "2.18.1", "httpcore2": "2.18.1"}
    if relative != PUBLISHED_MANAGED_LOCK or expected.get(package) != version:
        return False
    package_file = ROOT / "integrations/managed/package.json"
    launcher = json.loads(package_file.read_text(encoding="utf-8"))
    assert launcher["name"] == "@cnkang/qdrant-memory-launcher"
    assert launcher["version"] == PUBLISHED_LAUNCHER_VERSION
    digest = hashlib.sha256((ROOT / relative).read_bytes()).hexdigest()
    assert digest == PUBLISHED_MANAGED_LOCK_SHA256
    return True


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
    """Require fixed gRPC releases except for the exact published launcher lock."""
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
                relative = path.relative_to(ROOT)
                if is_published_managed_exception(relative, "grpcio", version):
                    continue
                assert_fixed(version, relative)
    assert found > 0

    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    versions = [
        package["version"] for package in lock["package"] if package["name"] == "grpcio"
    ]
    assert len(versions) == 1
    assert_fixed(versions[0], "uv.lock")


def test_dependency_locks_use_fixed_httpx2():
    """Require HTTPX2 2.18.2 except in the exact published managed launcher."""
    found = 0
    for pattern in (
        ".github/requirements-*-ci.txt",
        "runtime-locks/*.txt",
        "integrations/managed/requirements.lock",
    ):
        for path in sorted(ROOT.glob(pattern)):
            relative = path.relative_to(ROOT)
            text = path.read_text(encoding="utf-8")
            for package, version in re.findall(
                r"(?m)^(httpx2|httpcore2)==([^\s;\\]+)", text
            ):
                found += 1
                if is_published_managed_exception(relative, package, version):
                    continue
                assert tuple(int(part) for part in version.split(".")) >= (2, 18, 2), (
                    relative,
                    package,
                    version,
                )
    assert found > 0

    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    versions = {
        package["name"]: package["version"]
        for package in lock["package"]
        if package["name"] in ("httpx2", "httpcore2")
    }
    assert set(versions) == {"httpx2", "httpcore2"}
    for package, version in versions.items():
        assert tuple(int(part) for part in version.split(".")) >= (2, 18, 2), package


def test_published_exception_is_narrow(tmp_path, monkeypatch):
    """Reject vulnerable dependencies outside the exact published launcher lock."""
    module = sys.modules[__name__]
    for directory in (".github", "runtime-locks", "integrations/managed"):
        (tmp_path / directory).mkdir(parents=True)
    files = [
        *ROOT.glob(".github/requirements-*-ci.txt"),
        *ROOT.glob("runtime-locks/*.txt"),
        ROOT / PUBLISHED_MANAGED_LOCK,
        ROOT / "integrations/managed/package.json",
        ROOT / "uv.lock",
    ]
    for path in files:
        shutil.copyfile(path, tmp_path / path.relative_to(ROOT))
    monkeypatch.setattr(module, "ROOT", tmp_path)

    def check():
        """Run both dependency security checks against the copied files."""
        test_dependency_locks_use_fixed_grpc()
        test_dependency_locks_use_fixed_httpx2()

    check()
    for relative, before, after in (
        ("runtime-locks/linux-x64.txt", "grpcio==1.86.1", "grpcio==1.84.0"),
        (".github/requirements-mcp-ci.txt", "grpcio==1.86.1", "grpcio==1.84.0"),
        ("runtime-locks/linux-x64.txt", "httpx2==2.18.2", "httpx2==2.18.1"),
        (".github/requirements-mcp-ci.txt", "httpcore2==2.18.2", "httpcore2==2.18.1"),
        ("integrations/managed/requirements.lock", "grpcio==1.84.0", "grpcio==1.84.1"),
        ("integrations/managed/requirements.lock", "httpx2==2.18.1", "httpx2==2.18.0"),
        ("integrations/managed/package.json", "0.1.0-rc.16", "0.1.0-rc.17"),
    ):
        path = tmp_path / relative
        # Restore exact bytes rather than applying platform newline conversions.
        original = path.read_bytes()
        assert before.encode("utf-8") in original
        path.write_bytes(
            original.replace(before.encode("utf-8"), after.encode("utf-8"))
        )
        with pytest.raises(AssertionError):
            check()
        path.write_bytes(original)
        check()

    managed = tmp_path / PUBLISHED_MANAGED_LOCK
    original = managed.read_bytes()
    for changed in (original + b"\n# changed\n", original.replace(b"\n", b"\r\n")):
        assert changed != original
        managed.write_bytes(changed)
        with pytest.raises(AssertionError):
            check()
        managed.write_bytes(original)
        check()
